"""
Views for faculty directory, workload management, course assignments, and CSV exports.
"""

import csv
from django.http import HttpResponse
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import ListView, DetailView, CreateView, UpdateView, View
from django.urls import reverse_lazy, reverse
from django.db.models import Q
from django.contrib import messages
from .models import FacultyProfile, FacultyCourseAssignment, FacultyDesignation
from .forms import FacultyProfileForm, FacultyCourseAssignmentForm
from apps.institution.models import Department
from apps.accounts.permissions import RoleRequiredMixin, has_role
from apps.accounts.models import Role, AuditEvent


class FacultyListView(LoginRequiredMixin, ListView):
    model = FacultyProfile
    template_name = 'faculty/faculty_list.html'
    context_object_name = 'faculty_list'
    paginate_by = 20

    def get_queryset(self):
        qs = FacultyProfile.objects.select_related('user', 'department').prefetch_related('assignments').order_by('department__code', 'user__first_name')
        dept_f = self.request.GET.get('dept', '').strip()
        desig_f = self.request.GET.get('desig', '').strip()
        search_q = self.request.GET.get('q', '').strip()

        if dept_f:
            qs = qs.filter(department_id=dept_f)
        if desig_f:
            qs = qs.filter(designation=desig_f)
        if search_q:
            qs = qs.filter(
                Q(user__first_name__icontains=search_q) |
                Q(user__last_name__icontains=search_q) |
                Q(employee_id__icontains=search_q) |
                Q(specialization__icontains=search_q)
            )
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['departments'] = Department.objects.filter(is_active=True)
        context['designations'] = FacultyDesignation.choices
        context['selected_dept'] = self.request.GET.get('dept', '')
        context['selected_desig'] = self.request.GET.get('desig', '')
        context['search_q'] = self.request.GET.get('q', '')
        context['can_manage_faculty'] = has_role(
            self.request.user, Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD
        )
        return context


class FacultyDetailView(LoginRequiredMixin, DetailView):
    model = FacultyProfile
    template_name = 'faculty/faculty_detail.html'
    context_object_name = 'faculty_member'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['assignments'] = self.object.assignments.select_related(
            'course_offering__course', 'course_offering__academic_year',
            'course_offering__semester', 'course_offering__section'
        ).all()
        context['can_manage_faculty'] = has_role(
            self.request.user, Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD
        )
        return context


class FacultyCreateView(RoleRequiredMixin, CreateView):
    model = FacultyProfile
    form_class = FacultyProfileForm
    template_name = 'faculty/faculty_form.html'
    success_url = reverse_lazy('faculty:faculty_list')
    allowed_roles = (Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD)

    def form_valid(self, form):
        response = super().form_valid(form)
        fac = self.object
        AuditEvent.log(
            action='FACULTY_CREATED',
            user=self.request.user,
            request=self.request,
            resource_type='faculty.FacultyProfile',
            resource_id=str(fac.pk),
            details=f"Created faculty profile for '{fac.full_name}' ({fac.employee_id}) in {fac.department.code}."
        )
        messages.success(self.request, f"Faculty profile for '{fac.full_name}' created successfully.")
        return response


class FacultyUpdateView(RoleRequiredMixin, UpdateView):
    model = FacultyProfile
    form_class = FacultyProfileForm
    template_name = 'faculty/faculty_form.html'
    allowed_roles = (Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD)

    def get_success_url(self):
        return reverse('faculty:faculty_detail', kwargs={'pk': self.object.pk})

    def form_valid(self, form):
        response = super().form_valid(form)
        fac = self.object
        AuditEvent.log(
            action='FACULTY_UPDATED',
            user=self.request.user,
            request=self.request,
            resource_type='faculty.FacultyProfile',
            resource_id=str(fac.pk),
            details=f"Updated faculty profile for '{fac.full_name}' ({fac.employee_id})."
        )
        messages.success(self.request, f"Faculty profile for '{fac.full_name}' updated successfully.")
        return response


class FacultyAssignmentCreateView(RoleRequiredMixin, CreateView):
    model = FacultyCourseAssignment
    form_class = FacultyCourseAssignmentForm
    template_name = 'faculty/assignment_form.html'
    success_url = reverse_lazy('faculty:faculty_list')
    allowed_roles = (Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD)

    def form_valid(self, form):
        response = super().form_valid(form)
        assign = self.object
        AuditEvent.log(
            action='FACULTY_ASSIGNED',
            user=self.request.user,
            request=self.request,
            resource_type='faculty.FacultyCourseAssignment',
            resource_id=str(assign.pk),
            details=f"Assigned {assign.faculty.full_name} to teach {assign.course_offering} ({assign.weekly_hours} hrs/wk)."
        )
        messages.success(self.request, f"Teaching assignment created successfully.")
        return response


class FacultyExportCSVView(RoleRequiredMixin, View):
    """
    Exports the faculty directory to CSV.
    """
    allowed_roles = (Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.AUDITOR)

    def get(self, request):
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="faculty_roster.csv"'

        writer = csv.writer(response)
        writer.writerow([
            'Employee ID', 'Username', 'Full Name', 'Email', 'Department',
            'Designation', 'Qualification', 'Date of Joining', 'Specialization',
            'Is HOD', 'Weekly Workload Hours', 'Status'
        ])

        for f in FacultyProfile.objects.select_related('user', 'department').all():
            writer.writerow([
                f.employee_id,
                f.user.username,
                f.full_name,
                f.email,
                f.department.code,
                f.get_designation_display(),
                f.qualification,
                f.date_of_joining,
                f.specialization,
                'Yes' if f.is_hod else 'No',
                f.total_weekly_workload,
                'Active' if f.is_active else 'Inactive'
            ])

        AuditEvent.log(
            action='FACULTY_EXPORTED_CSV',
            user=request.user,
            request=request,
            details="Exported faculty directory to CSV."
        )
        return response
