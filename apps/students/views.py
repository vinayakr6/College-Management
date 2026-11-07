"""
Views for student directory, admission profiles, course enrollments,
and safe CSV import/export.
"""

import csv
import io
from datetime import datetime
from django.http import HttpResponse
from django.contrib.auth.models import User
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import ListView, DetailView, CreateView, UpdateView, View, FormView
from django.urls import reverse_lazy, reverse
from django.db.models import Q
from django.contrib import messages
from django.shortcuts import render, redirect
from .models import StudentProfile, StudentCourseEnrollment, AdmissionQuota, EnrollmentStatus
from .forms import StudentProfileForm, StudentCourseEnrollmentForm, StudentCSVImportForm
from apps.institution.models import Program, Cohort, Section
from apps.accounts.permissions import RoleRequiredMixin, has_role
from apps.accounts.models import Role, AuditEvent


class StudentListView(LoginRequiredMixin, ListView):
    model = StudentProfile
    template_name = 'students/student_list.html'
    context_object_name = 'students'
    paginate_by = 20

    def get_queryset(self):
        qs = StudentProfile.objects.select_related(
            'user', 'program', 'cohort', 'cohort__regulation_scheme', 'current_section'
        ).order_by('usn')

        prog_f = self.request.GET.get('program', '').strip()
        cohort_f = self.request.GET.get('cohort', '').strip()
        quota_f = self.request.GET.get('quota', '').strip()
        status_f = self.request.GET.get('status', '').strip()
        search_q = self.request.GET.get('q', '').strip()

        if prog_f:
            qs = qs.filter(program_id=prog_f)
        if cohort_f:
            qs = qs.filter(cohort_id=cohort_f)
        if quota_f:
            qs = qs.filter(admission_quota=quota_f)
        if status_f:
            qs = qs.filter(enrollment_status=status_f)
        if search_q:
            qs = qs.filter(
                Q(usn__icontains=search_q) |
                Q(user__first_name__icontains=search_q) |
                Q(user__last_name__icontains=search_q) |
                Q(user__email__icontains=search_q)
            )
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['programs'] = Program.objects.filter(is_active=True)
        context['cohorts'] = Cohort.objects.all()
        context['quotas'] = AdmissionQuota.choices
        context['statuses'] = EnrollmentStatus.choices
        context['selected_prog'] = self.request.GET.get('program', '')
        context['selected_cohort'] = self.request.GET.get('cohort', '')
        context['selected_quota'] = self.request.GET.get('quota', '')
        context['selected_status'] = self.request.GET.get('status', '')
        context['search_q'] = self.request.GET.get('q', '')
        context['can_manage_students'] = has_role(
            self.request.user, Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD
        )
        return context


class StudentDetailView(LoginRequiredMixin, DetailView):
    model = StudentProfile
    template_name = 'students/student_detail.html'
    context_object_name = 'student'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['enrollments'] = self.object.course_enrollments.select_related(
            'course_offering__course', 'course_offering__academic_year',
            'course_offering__semester', 'course_offering__section'
        ).all()
        context['can_manage_students'] = has_role(
            self.request.user, Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD
        )
        return context


class StudentCreateView(RoleRequiredMixin, CreateView):
    model = StudentProfile
    form_class = StudentProfileForm
    template_name = 'students/student_form.html'
    success_url = reverse_lazy('students:student_list')
    allowed_roles = (Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD)

    def form_valid(self, form):
        response = super().form_valid(form)
        student = self.object
        AuditEvent.log(
            action='STUDENT_CREATED',
            user=self.request.user,
            request=self.request,
            resource_type='students.StudentProfile',
            resource_id=str(student.pk),
            details=f"Created student record '{student.usn}' ({student.full_name}) in cohort '{student.cohort.name}'."
        )
        messages.success(self.request, f"Student '{student.usn}' registered successfully.")
        return response


class StudentUpdateView(RoleRequiredMixin, UpdateView):
    model = StudentProfile
    form_class = StudentProfileForm
    template_name = 'students/student_form.html'
    allowed_roles = (Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD)

    def get_success_url(self):
        return reverse('students:student_detail', kwargs={'pk': self.object.pk})

    def form_valid(self, form):
        response = super().form_valid(form)
        student = self.object
        AuditEvent.log(
            action='STUDENT_UPDATED',
            user=self.request.user,
            request=self.request,
            resource_type='students.StudentProfile',
            resource_id=str(student.pk),
            details=f"Updated student record '{student.usn}'."
        )
        messages.success(self.request, f"Student '{student.usn}' updated successfully.")
        return response


class StudentCourseEnrollmentCreateView(RoleRequiredMixin, CreateView):
    model = StudentCourseEnrollment
    form_class = StudentCourseEnrollmentForm
    template_name = 'students/enrollment_form.html'
    success_url = reverse_lazy('students:student_list')
    allowed_roles = (Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD)

    def form_valid(self, form):
        response = super().form_valid(form)
        enr = self.object
        AuditEvent.log(
            action='STUDENT_ENROLLED',
            user=self.request.user,
            request=self.request,
            resource_type='students.StudentCourseEnrollment',
            resource_id=str(enr.pk),
            details=f"Enrolled student '{enr.student.usn}' in '{enr.course_offering}'."
        )
        messages.success(self.request, f"Course enrollment created successfully.")
        return response


class StudentExportCSVView(RoleRequiredMixin, View):
    """
    Exports the student roster to CSV, preserving cohort and scheme versioning.
    """
    allowed_roles = (Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.AUDITOR)

    def get(self, request):
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="student_roster.csv"'

        writer = csv.writer(response)
        writer.writerow([
            'USN', 'Username', 'First Name', 'Last Name', 'Email',
            'Program Code', 'Cohort Batch', 'Regulation Scheme',
            'Outcome Framework', 'Total POs', 'Current Section',
            'Admission Quota', 'Admission Date', 'Enrollment Status'
        ])

        for s in StudentProfile.objects.select_related(
            'user', 'program', 'cohort', 'cohort__regulation_scheme', 'current_section'
        ).all():
            writer.writerow([
                s.usn,
                s.user.username,
                s.user.first_name,
                s.user.last_name,
                s.email,
                s.program.code,
                s.cohort.name,
                s.regulation_scheme.name,
                s.outcome_framework,
                s.po_count,
                s.current_section.name if s.current_section else '-',
                s.get_admission_quota_display(),
                s.admission_date,
                s.get_enrollment_status_display()
            ])

        AuditEvent.log(
            action='STUDENT_EXPORTED_CSV',
            user=request.user,
            request=request,
            details="Exported student roster to CSV."
        )
        return response


class StudentImportCSVView(RoleRequiredMixin, View):
    """
    Safe CSV import engine for student records.
    Offers dry-run preview, verifies cohort & scheme linkage, and catches duplicates.
    """
    allowed_roles = (Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD)
    template_name = 'students/student_import.html'

    def get(self, request):
        form = StudentCSVImportForm()
        return render(request, self.template_name, {'form': form})

    def post(self, request):
        form = StudentCSVImportForm(request.POST, request.FILES)
        if not form.is_valid():
            return render(request, self.template_name, {'form': form})

        csv_file = form.cleaned_data['csv_file']
        dry_run = form.cleaned_data['dry_run']

        if not csv_file.name.endswith('.csv'):
            messages.error(request, "Only valid .csv files are supported.")
            return render(request, self.template_name, {'form': form})

        try:
            decoded_file = csv_file.read().decode('utf-8-sig')
            reader = csv.DictReader(io.StringIO(decoded_file))
        except Exception as e:
            messages.error(request, f"Error decoding CSV file: {str(e)}")
            return render(request, self.template_name, {'form': form})

        results = {
            'dry_run': dry_run,
            'total_rows': 0,
            'valid_count': 0,
            'error_count': 0,
            'rows_report': []
        }

        # Cache existing USNs and usernames for quick duplicate checking
        existing_usns = set(StudentProfile.objects.values_list('usn', flat=True))
        existing_usernames = set(User.objects.values_list('username', flat=True))
        seen_in_csv = set()

        # Cache cohorts and programs
        cohorts_by_name = {c.name.strip().lower(): c for c in Cohort.objects.select_related('regulation_scheme', 'program')}
        programs_by_code = {p.code.strip().upper(): p for p in Program.objects.all()}

        created_records = []

        for row_idx, row in enumerate(reader, start=2):
            results['total_rows'] += 1
            usn = row.get('USN', '').strip().upper()
            username = row.get('Username', '').strip() or usn.lower()
            first_name = row.get('First Name', '').strip()
            last_name = row.get('Last Name', '').strip()
            email = row.get('Email', '').strip()
            cohort_name = row.get('Cohort Batch', '').strip()
            program_code = row.get('Program Code', '').strip().upper()
            admission_date_str = row.get('Admission Date', '').strip()

            row_errors = []

            if not usn:
                row_errors.append("Missing USN.")
            elif usn in existing_usns:
                row_errors.append(f"USN '{usn}' already exists in database.")
            elif usn in seen_in_csv:
                row_errors.append(f"Duplicate USN '{usn}' found within this CSV.")
            else:
                seen_in_csv.add(usn)

            if username in existing_usernames:
                row_errors.append(f"Username '{username}' already exists.")

            cohort = cohorts_by_name.get(cohort_name.lower())
            if not cohort:
                row_errors.append(f"Cohort '{cohort_name}' not found. Verify cohort exists.")

            program = programs_by_code.get(program_code)
            if not program:
                row_errors.append(f"Program '{program_code}' not found.")

            parsed_date = None
            if admission_date_str:
                for fmt in ('%Y-%m-%d', '%d-%m-%Y', '%d/%m/%Y'):
                    try:
                        parsed_date = datetime.strptime(admission_date_str, fmt).date()
                        break
                    except ValueError:
                        pass
                if not parsed_date:
                    row_errors.append(f"Invalid date format '{admission_date_str}'. Use YYYY-MM-DD.")
            else:
                parsed_date = datetime.today().date()

            if row_errors:
                results['error_count'] += 1
                results['rows_report'].append({
                    'row_idx': row_idx,
                    'usn': usn,
                    'name': f"{first_name} {last_name}",
                    'status': 'Error',
                    'messages': row_errors
                })
            else:
                results['valid_count'] += 1
                results['rows_report'].append({
                    'row_idx': row_idx,
                    'usn': usn,
                    'name': f"{first_name} {last_name}",
                    'cohort': cohort.name,
                    'scheme': cohort.regulation_scheme.name,
                    'po_count': cohort.po_count,
                    'status': 'Valid' if dry_run else 'Imported',
                    'messages': [f"Scheme: {cohort.regulation_scheme.name} ({cohort.po_count} POs)"]
                })

                if not dry_run:
                    # Create actual user and student record
                    user = User.objects.create_user(
                        username=username,
                        email=email or f"{usn.lower()}@vtu-college.edu",
                        password='CollegeAdmin@2026',
                        first_name=first_name,
                        last_name=last_name
                    )
                    user.profile.role = Role.STUDENT
                    user.profile.employee_or_usn = usn
                    user.profile.department = program.department
                    user.profile.save()

                    student = StudentProfile.objects.create(
                        user=user,
                        usn=usn,
                        program=program,
                        cohort=cohort,
                        admission_date=parsed_date
                    )
                    existing_usns.add(usn)
                    existing_usernames.add(username)
                    created_records.append(student)

        if not dry_run:
            AuditEvent.log(
                action='STUDENT_BULK_IMPORT',
                user=request.user,
                request=request,
                details=f"Imported {len(created_records)} student records from CSV '{csv_file.name}'."
            )
            messages.success(request, f"Successfully imported {len(created_records)} student records.")
        else:
            messages.info(request, f"Dry-run preview completed. {results['valid_count']} valid rows, {results['error_count']} issues.")

        return render(request, self.template_name, {
            'form': form,
            'results': results
        })
