import csv
from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from django.views.generic import ListView, DetailView, CreateView, UpdateView, TemplateView, View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy, reverse
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages
from django.http import HttpResponse, HttpResponseForbidden
from apps.accounts.permissions import RoleRequiredMixin
from apps.accounts.models import Role, log_audit_event
from apps.institution.models import AcademicYear, Semester, Section, Department
from apps.faculty.models import FacultyProfile, FacultyCourseAssignment
from apps.students.models import StudentProfile, StudentCourseEnrollment
from apps.academics.models import CourseOffering
from apps.timetable.models import TimeSlot
from .models import (
    AttendancePolicy, ClassSession, AttendanceRecord,
    AttendanceCorrectionRequest, AttendanceStatus, SessionType, SessionStatus, CorrectionStatus
)
from .forms import (
    AttendancePolicyForm, ClassSessionForm,
    AttendanceCorrectionRequestForm, AttendanceCorrectionReviewForm
)


class AttendancePolicyListView(RoleRequiredMixin, ListView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.IQAC_NBA, Role.HOD]
    model = AttendancePolicy
    template_name = 'attendance/policy_list.html'
    context_object_name = 'policies'


class AttendancePolicyCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.IQAC_NBA]
    model = AttendancePolicy
    form_class = AttendancePolicyForm
    template_name = 'attendance/policy_form.html'
    success_url = reverse_lazy('attendance:policy_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='AttendancePolicy',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Created attendance policy: {self.object.name} (Min: {self.object.minimum_percentage_required}%)"
        )
        messages.success(self.request, f"Attendance policy '{self.object.name}' created.")
        return response


class AttendancePolicyUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.IQAC_NBA]
    model = AttendancePolicy
    form_class = AttendancePolicyForm
    template_name = 'attendance/policy_form.html'
    success_url = reverse_lazy('attendance:policy_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        log_audit_event(
            action='UPDATE',
            model_name='AttendancePolicy',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Updated attendance policy: {self.object.name}"
        )
        messages.success(self.request, f"Attendance policy '{self.object.name}' updated.")
        return response


class FacultyAttendanceDashboardView(LoginRequiredMixin, TemplateView):
    """
    Landing dashboard for attendance recording.
    Displays course offerings assigned to faculty or all active offerings for HOD/Principal.
    """
    template_name = 'attendance/dashboard.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        profile = getattr(user, 'profile', None)

        if profile and profile.role == Role.FACULTY and hasattr(user, 'faculty_profile'):
            faculty = user.faculty_profile
            assignments = FacultyCourseAssignment.objects.filter(
                faculty=faculty,
                course_offering__is_active=True
            ).select_related('course_offering__course', 'course_offering__section', 'course_offering__semester', 'course_offering__academic_year')
            recent_sessions = ClassSession.objects.filter(faculty=faculty).select_related(
                'course_offering__course', 'section'
            ).order_by('-session_date', '-created_at')[:10]
        else:
            assignments = FacultyCourseAssignment.objects.filter(
                course_offering__is_active=True
            ).select_related('faculty__user', 'course_offering__course', 'course_offering__section', 'course_offering__semester', 'course_offering__academic_year')
            recent_sessions = ClassSession.objects.all().select_related(
                'faculty__user', 'course_offering__course', 'section'
            ).order_by('-session_date', '-created_at')[:10]

        ctx['assignments'] = assignments
        ctx['recent_sessions'] = recent_sessions
        ctx['pending_corrections_count'] = AttendanceCorrectionRequest.objects.filter(status=CorrectionStatus.PENDING).count()
        return ctx


class TakeAttendanceView(LoginRequiredMixin, View):
    """
    Two-step and single-screen interface for faculty to record session attendance for a course offering.
    """
    template_name = 'attendance/take_attendance.html'

    def get(self, request, *args, **kwargs):
        offering_id = request.GET.get('offering')
        selected_offering = None
        students = []
        user = request.user
        profile = getattr(user, 'profile', None)

        # Offerings available for selection
        if profile and profile.role == Role.FACULTY and hasattr(user, 'faculty_profile'):
            offerings = CourseOffering.objects.filter(
                faculty_assignments__faculty=user.faculty_profile,
                is_active=True
            ).select_related('course', 'academic_year', 'semester', 'section').distinct()
        else:
            offerings = CourseOffering.objects.filter(
                is_active=True
            ).select_related('course', 'academic_year', 'semester', 'section').distinct()

        if offering_id:
            selected_offering = get_object_or_404(CourseOffering, pk=offering_id)
            # Find enrolled students
            enrollments = StudentCourseEnrollment.objects.filter(
                course_offering=selected_offering,
                is_active=True
            ).select_related('student__user', 'student__cohort')

            if selected_offering.section:
                enrollments = enrollments.filter(student__current_section=selected_offering.section)

            students = [e.student for e in enrollments.order_by('student__usn')]

        time_slots = TimeSlot.objects.filter(is_recess_or_lunch=False).order_by('day_of_week', 'slot_number')

        return render(request, self.template_name, {
            'offerings': offerings,
            'selected_offering': selected_offering,
            'students': students,
            'time_slots': time_slots,
            'today': timezone.now().date().isoformat(),
            'session_types': SessionType.choices,
        })

    def post(self, request, *args, **kwargs):
        offering_id = request.POST.get('course_offering')
        offering = get_object_or_404(CourseOffering, pk=offering_id)

        session_date = request.POST.get('session_date')
        session_type = request.POST.get('session_type', SessionType.THEORY)
        hours_conducted = int(request.POST.get('hours_conducted', 1))
        topic_covered = request.POST.get('topic_covered', '').strip()
        time_slot_id = request.POST.get('time_slot') or None

        # Determine faculty
        if hasattr(request.user, 'faculty_profile'):
            faculty = request.user.faculty_profile
        else:
            # If admin or HOD recording, pick primary assigned faculty or fallback
            assignment = offering.faculty_assignments.first()
            if assignment:
                faculty = assignment.faculty
            else:
                messages.error(request, "No faculty is assigned to this course offering. Please assign faculty first.")
                return redirect('attendance:take_attendance')

        section = offering.section
        if not section:
            # Fallback: find first section of students or any
            section = Section.objects.filter(semester=offering.semester).first()

        if not topic_covered:
            messages.error(request, "Please specify the topic or laboratory experiment covered in this session.")
            return redirect(f"{reverse('attendance:take_attendance')}?offering={offering.pk}")

        with transaction.atomic():
            session = ClassSession.objects.create(
                course_offering=offering,
                faculty=faculty,
                section=section,
                session_date=session_date,
                time_slot_id=time_slot_id,
                session_type=session_type,
                hours_conducted=hours_conducted,
                topic_covered=topic_covered,
                status=SessionStatus.CONDUCTED,
                attendance_taken=True
            )

            # Get enrolled students
            enrollments = StudentCourseEnrollment.objects.filter(
                course_offering=offering,
                is_active=True
            ).select_related('student')
            if section:
                enrollments = enrollments.filter(student__current_section=section)

            records_to_create = []
            for enrollment in enrollments:
                student = enrollment.student
                status_field = f"status_{student.id}"
                remarks_field = f"remarks_{student.id}"

                status = request.POST.get(status_field, AttendanceStatus.PRESENT)
                remarks = request.POST.get(remarks_field, '').strip()

                records_to_create.append(AttendanceRecord(
                    session=session,
                    student=student,
                    status=status,
                    remarks=remarks,
                    recorded_by=request.user
                ))

            AttendanceRecord.objects.bulk_create(records_to_create)

            log_audit_event(
                action='CREATE',
                model_name='ClassSession',
                object_id=str(session.pk),
                object_repr=str(session),
                user=request.user,
                details=(
                    f"Recorded attendance for {offering.course.code} on {session_date} "
                    f"({len(records_to_create)} students, {hours_conducted} hr(s))"
                )
            )

        messages.success(request, f"Attendance recorded successfully for {offering.course.code} ({len(records_to_create)} students).")
        return redirect('attendance:session_detail', pk=session.pk)


class ClassSessionDetailView(LoginRequiredMixin, DetailView):
    model = ClassSession
    template_name = 'attendance/session_detail.html'
    context_object_name = 'session'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        records = self.object.attendance_records.select_related('student__user', 'student__cohort').order_by('student__usn')
        ctx['records'] = records
        ctx['can_request_correction'] = self.request.user.is_authenticated
        return ctx


class ClassSessionListView(LoginRequiredMixin, ListView):
    model = ClassSession
    template_name = 'attendance/session_list.html'
    context_object_name = 'sessions'
    paginate_by = 25

    def get_queryset(self):
        qs = ClassSession.objects.select_related(
            'course_offering__course', 'faculty__user', 'section', 'time_slot'
        ).all().order_by('-session_date', '-created_at')

        offering_id = self.request.GET.get('offering')
        if offering_id:
            qs = qs.filter(course_offering_id=offering_id)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['offerings'] = CourseOffering.objects.filter(is_active=True).select_related('course', 'section')
        ctx['selected_offering'] = self.request.GET.get('offering')
        return ctx


class StudentAttendanceRegisterView(LoginRequiredMixin, TemplateView):
    """
    Student-level attendance register and eligibility evaluation view.
    Displays course-by-course attended hours, total conducted hours, percentage,
    and official VTU eligibility status according to versioned AttendancePolicy.
    """
    template_name = 'attendance/student_attendance.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        profile = getattr(user, 'profile', None)

        student_id = self.request.GET.get('student_id')
        selected_student = None

        if profile and profile.role == Role.STUDENT and hasattr(user, 'student_profile'):
            selected_student = user.student_profile
        elif student_id:
            selected_student = get_object_or_404(StudentProfile, pk=student_id)
        else:
            # For staff viewing without param, take first student
            selected_student = StudentProfile.objects.select_related('user', 'program', 'cohort__regulation_scheme').first()

        course_summaries = []
        overall_total_hours = 0
        overall_attended_hours = 0

        if selected_student:
            enrollments = StudentCourseEnrollment.objects.filter(
                student=selected_student,
                is_active=True
            ).select_related('course_offering__course', 'course_offering__semester', 'course_offering__academic_year')

            scheme = selected_student.cohort.regulation_scheme
            policy = AttendancePolicy.get_policy_for_scheme(scheme)

            for enrollment in enrollments:
                offering = enrollment.course_offering
                sessions = ClassSession.objects.filter(
                    course_offering=offering,
                    status=SessionStatus.CONDUCTED,
                    attendance_taken=True
                )
                if selected_student.current_section:
                    sessions = sessions.filter(section=selected_student.current_section)

                # Total hours conducted
                total_hours = sum(s.hours_conducted for s in sessions)

                # Attended records
                records = AttendanceRecord.objects.filter(
                    session__in=sessions,
                    student=selected_student
                ).select_related('session')

                attended_hours = 0
                absent_hours = 0
                od_hours = 0
                medical_hours = 0

                for r in records:
                    h = r.session.hours_conducted
                    if r.status == AttendanceStatus.PRESENT:
                        attended_hours += h
                    elif r.status == AttendanceStatus.ON_DUTY:
                        od_hours += h
                        if policy.count_od_as_present:
                            attended_hours += h
                    elif r.status == AttendanceStatus.MEDICAL:
                        medical_hours += h
                    else:
                        absent_hours += h

                # If total_hours is 0, percentage is 100.0 (no sessions held yet)
                if total_hours > 0:
                    pct = round((attended_hours / total_hours) * 100, 2)
                else:
                    pct = 100.00

                status_code, status_label, badge_class = policy.evaluate_status(pct)

                overall_total_hours += total_hours
                overall_attended_hours += attended_hours

                course_summaries.append({
                    'offering': offering,
                    'course': offering.course,
                    'total_hours': total_hours,
                    'attended_hours': attended_hours,
                    'absent_hours': absent_hours,
                    'od_hours': od_hours,
                    'medical_hours': medical_hours,
                    'percentage': pct,
                    'status_code': status_code,
                    'status_label': status_label,
                    'badge_class': badge_class,
                })

            overall_pct = (
                round((overall_attended_hours / overall_total_hours) * 100, 2)
                if overall_total_hours > 0 else 100.00
            )
            overall_status_code, overall_status_label, overall_badge_class = policy.evaluate_status(overall_pct)

            ctx.update({
                'selected_student': selected_student,
                'policy': policy,
                'course_summaries': course_summaries,
                'overall_total_hours': overall_total_hours,
                'overall_attended_hours': overall_attended_hours,
                'overall_pct': overall_pct,
                'overall_status_label': overall_status_label,
                'overall_badge_class': overall_badge_class,
            })

        # List of students for selector if staff
        if profile and profile.role != Role.STUDENT:
            ctx['students_list'] = StudentProfile.objects.select_related('user', 'program').all().order_by('usn')[:50]

        return ctx


class AttendanceShortageReportView(RoleRequiredMixin, TemplateView):
    """
    Departmental & institutional attendance shortage report.
    Flags students below 85% (condonation needed) and below 75% (critical / NSAR detained).
    Supports CSV export for official VTU notices.
    """
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.EXAM_CELL, Role.IQAC_NBA]
    template_name = 'attendance/shortage_report.html'

    def get(self, request, *args, **kwargs):
        export = request.GET.get('export')
        if export == 'csv':
            return self.export_csv(request)
        return super().get(request, *args, **kwargs)

    def get_shortage_data(self, request):
        dept_id = request.GET.get('department')
        sem_id = request.GET.get('semester')
        threshold = Decimal(request.GET.get('threshold', '85.0'))

        offerings = CourseOffering.objects.filter(is_active=True).select_related(
            'course__department', 'semester', 'academic_year', 'section'
        )
        if dept_id:
            offerings = offerings.filter(course__department_id=dept_id)
        if sem_id:
            offerings = offerings.filter(semester_id=sem_id)

        shortage_rows = []

        for offering in offerings:
            scheme = offering.course.scheme
            policy = AttendancePolicy.get_policy_for_scheme(scheme)

            sessions = ClassSession.objects.filter(
                course_offering=offering,
                status=SessionStatus.CONDUCTED,
                attendance_taken=True
            )
            total_hours = sum(s.hours_conducted for s in sessions)
            if total_hours == 0:
                continue

            enrollments = StudentCourseEnrollment.objects.filter(
                course_offering=offering,
                is_active=True
            ).select_related('student__user', 'student__cohort')

            for enr in enrollments:
                student = enr.student
                records = AttendanceRecord.objects.filter(
                    session__in=sessions,
                    student=student
                ).select_related('session')

                attended_hours = 0
                for r in records:
                    if r.status == AttendanceStatus.PRESENT:
                        attended_hours += r.session.hours_conducted
                    elif r.status == AttendanceStatus.ON_DUTY and policy.count_od_as_present:
                        attended_hours += r.session.hours_conducted

                pct = round((attended_hours / total_hours) * 100, 2)
                if Decimal(str(pct)) < threshold:
                    status_code, status_label, badge_class = policy.evaluate_status(pct)
                    shortage_rows.append({
                        'usn': student.usn,
                        'name': student.full_name,
                        'department': student.program.department.code,
                        'course_code': offering.course.code,
                        'course_title': offering.course.title,
                        'section': offering.section.name if offering.section else 'All',
                        'total_hours': total_hours,
                        'attended_hours': attended_hours,
                        'percentage': pct,
                        'status_code': status_code,
                        'status_label': status_label,
                        'badge_class': badge_class,
                    })

        # Sort by percentage ascending (most critical first)
        shortage_rows.sort(key=lambda r: r['percentage'])
        return shortage_rows

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['departments'] = Department.objects.all().order_by('name')
        ctx['semesters'] = Semester.objects.all().order_by('number')
        ctx['selected_dept'] = self.request.GET.get('department')
        ctx['selected_sem'] = self.request.GET.get('semester')
        ctx['threshold'] = self.request.GET.get('threshold', '85.0')
        ctx['shortage_rows'] = self.get_shortage_data(self.request)
        ctx['critical_count'] = sum(1 for r in ctx['shortage_rows'] if r['percentage'] < 75.0)
        ctx['condonation_count'] = sum(1 for r in ctx['shortage_rows'] if 75.0 <= r['percentage'] < 85.0)
        return ctx

    def export_csv(self, request):
        shortage_rows = self.get_shortage_data(request)
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="attendance_shortage_report.csv"'

        writer = csv.writer(response)
        writer.writerow([
            'USN', 'Student Name', 'Department', 'Course Code', 'Course Title',
            'Section', 'Total Conducted Hours', 'Attended Hours', 'Attendance %', 'VTU Eligibility Status'
        ])
        for r in shortage_rows:
            writer.writerow([
                r['usn'], r['name'], r['department'], r['course_code'], r['course_title'],
                r['section'], r['total_hours'], r['attended_hours'], f"{r['percentage']}%", r['status_label']
            ])
        return response


class AttendanceCorrectionRequestCreateView(LoginRequiredMixin, CreateView):
    """
    Allows faculty to submit a formal correction request for an attendance record.
    """
    model = AttendanceCorrectionRequest
    form_class = AttendanceCorrectionRequestForm
    template_name = 'attendance/correction_form.html'

    def dispatch(self, request, *args, **kwargs):
        self.record = get_object_or_404(AttendanceRecord, pk=kwargs['record_id'])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['record'] = self.record
        return ctx

    def form_valid(self, form):
        form.instance.attendance_record = self.record
        form.instance.requested_by = self.request.user
        form.instance.original_status = self.record.status
        form.instance.status = CorrectionStatus.PENDING
        response = super().form_valid(form)

        log_audit_event(
            action='CREATE',
            model_name='AttendanceCorrectionRequest',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=(
                f"Submitted correction request for USN {self.record.student.usn} "
                f"on {self.record.session.session_date}: {self.record.status} -> {self.object.proposed_status}"
            )
        )
        messages.success(self.request, "Correction request submitted successfully for HOD / Principal review.")
        return response

    def get_success_url(self):
        return reverse('attendance:session_detail', kwargs={'pk': self.record.session.pk})


class AttendanceCorrectionRequestListView(RoleRequiredMixin, ListView):
    """
    Review inbox for HOD / Principal / Administrator to view pending & processed correction requests.
    """
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD]
    model = AttendanceCorrectionRequest
    template_name = 'attendance/correction_list.html'
    context_object_name = 'corrections'

    def get_queryset(self):
        return AttendanceCorrectionRequest.objects.select_related(
            'attendance_record__student__user',
            'attendance_record__session__course_offering__course',
            'requested_by',
            'reviewed_by'
        ).all().order_by('-created_at')


class AttendanceCorrectionReviewView(RoleRequiredMixin, UpdateView):
    """
    Formal authorization workflow to approve or reject attendance correction.
    Upon approval, updates the underlying AttendanceRecord and logs an immutable audit event.
    """
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD]
    model = AttendanceCorrectionRequest
    form_class = AttendanceCorrectionReviewForm
    template_name = 'attendance/correction_review.html'
    success_url = reverse_lazy('attendance:correction_list')

    def form_valid(self, form):
        with transaction.atomic():
            correction = form.save(commit=False)
            correction.reviewed_by = self.request.user
            correction.reviewed_at = timezone.now()
            correction.save()

            if correction.status == CorrectionStatus.APPROVED:
                record = correction.attendance_record
                old_status = record.status
                record.status = correction.proposed_status
                record.remarks = f"Corrected via Request #{correction.id}: {correction.reason[:100]}"
                record.save()

                log_audit_event(
                    action='APPROVE',
                    model_name='AttendanceCorrectionRequest',
                    object_id=str(correction.pk),
                    object_repr=str(correction),
                    user=self.request.user,
                    details=(
                        f"Approved attendance correction #{correction.id} for USN {record.student.usn}. "
                        f"Status changed from {old_status} to {record.status}."
                    )
                )
                messages.success(self.request, f"Correction #{correction.id} approved and applied to attendance register.")
            else:
                log_audit_event(
                    action='REJECT',
                    model_name='AttendanceCorrectionRequest',
                    object_id=str(correction.pk),
                    object_repr=str(correction),
                    user=self.request.user,
                    details=f"Rejected attendance correction #{correction.id} for USN {correction.attendance_record.student.usn}."
                )
                messages.warning(self.request, f"Correction #{correction.id} rejected.")

        return redirect(self.success_url)
