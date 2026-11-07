"""
Views for course catalogue and course offerings.
"""

from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import ListView, DetailView, CreateView, UpdateView
from django.urls import reverse_lazy, reverse
from django.db.models import Q
from django.contrib import messages
from .models import Course, CourseOffering, CourseType
from .forms import CourseForm, CourseOfferingForm
from apps.institution.models import Department, AcademicRegulationScheme, AcademicYear, Semester
from apps.accounts.permissions import RoleRequiredMixin, has_role
from apps.accounts.models import Role, AuditEvent


class CourseListView(LoginRequiredMixin, ListView):
    model = Course
    template_name = 'academics/course_list.html'
    context_object_name = 'courses'
    paginate_by = 20

    def get_queryset(self):
        qs = Course.objects.select_related('department', 'scheme').order_by('scheme__scheme_year', 'code')
        dept_f = self.request.GET.get('dept', '').strip()
        scheme_f = self.request.GET.get('scheme', '').strip()
        type_f = self.request.GET.get('type', '').strip()
        search_q = self.request.GET.get('q', '').strip()

        if dept_f:
            qs = qs.filter(department_id=dept_f)
        if scheme_f:
            qs = qs.filter(scheme_id=scheme_f)
        if type_f:
            qs = qs.filter(course_type=type_f)
        if search_q:
            qs = qs.filter(
                Q(code__icontains=search_q) |
                Q(title__icontains=search_q) |
                Q(syllabus_summary__icontains=search_q)
            )
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['departments'] = Department.objects.filter(is_active=True)
        context['schemes'] = AcademicRegulationScheme.objects.all()
        context['course_types'] = CourseType.choices
        context['selected_dept'] = self.request.GET.get('dept', '')
        context['selected_scheme'] = self.request.GET.get('scheme', '')
        context['selected_type'] = self.request.GET.get('type', '')
        context['search_q'] = self.request.GET.get('q', '')
        context['can_manage_courses'] = has_role(
            self.request.user, Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD
        )
        return context


class CourseDetailView(LoginRequiredMixin, DetailView):
    model = Course
    template_name = 'academics/course_detail.html'
    context_object_name = 'course'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['offerings'] = self.object.offerings.select_related(
            'academic_year', 'semester', 'section'
        ).prefetch_related('faculty_assignments__faculty__user')
        context['can_manage_courses'] = has_role(
            self.request.user, Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD
        )
        return context


class CourseCreateView(RoleRequiredMixin, CreateView):
    model = Course
    form_class = CourseForm
    template_name = 'academics/course_form.html'
    success_url = reverse_lazy('academics:course_list')
    allowed_roles = (Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD)

    def form_valid(self, form):
        response = super().form_valid(form)
        course = self.object
        AuditEvent.log(
            action='COURSE_CREATED',
            user=self.request.user,
            request=self.request,
            resource_type='academics.Course',
            resource_id=str(course.pk),
            details=f"Created course '{course.code}: {course.title}' under '{course.scheme.name}'."
        )
        messages.success(self.request, f"Course '{course.code}' registered successfully.")
        return response


class CourseUpdateView(RoleRequiredMixin, UpdateView):
    model = Course
    form_class = CourseForm
    template_name = 'academics/course_form.html'
    allowed_roles = (Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD)

    def get_success_url(self):
        return reverse('academics:course_detail', kwargs={'pk': self.object.pk})

    def form_valid(self, form):
        response = super().form_valid(form)
        course = self.object
        AuditEvent.log(
            action='COURSE_UPDATED',
            user=self.request.user,
            request=self.request,
            resource_type='academics.Course',
            resource_id=str(course.pk),
            details=f"Updated course '{course.code}: {course.title}'."
        )
        messages.success(self.request, f"Course '{course.code}' updated successfully.")
        return response


class CourseOfferingListView(LoginRequiredMixin, ListView):
    model = CourseOffering
    template_name = 'academics/offering_list.html'
    context_object_name = 'offerings'
    paginate_by = 25

    def get_queryset(self):
        qs = CourseOffering.objects.select_related(
            'course', 'course__department', 'course__scheme',
            'academic_year', 'semester', 'section'
        ).prefetch_related('faculty_assignments__faculty__user').order_by(
            '-academic_year__start_date', 'semester__number', 'course__code'
        )
        ay_f = self.request.GET.get('academic_year', '').strip()
        dept_f = self.request.GET.get('dept', '').strip()

        if ay_f:
            qs = qs.filter(academic_year_id=ay_f)
        if dept_f:
            qs = qs.filter(course__department_id=dept_f)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['academic_years'] = AcademicYear.objects.all()
        context['departments'] = Department.objects.filter(is_active=True)
        context['selected_ay'] = self.request.GET.get('academic_year', '')
        context['selected_dept'] = self.request.GET.get('dept', '')
        context['can_manage_offerings'] = has_role(
            self.request.user, Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD
        )
        return context


class CourseOfferingCreateView(RoleRequiredMixin, CreateView):
    model = CourseOffering
    form_class = CourseOfferingForm
    template_name = 'academics/offering_form.html'
    success_url = reverse_lazy('academics:offering_list')
    allowed_roles = (Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD)

    def form_valid(self, form):
        response = super().form_valid(form)
        offering = self.object
        AuditEvent.log(
            action='COURSE_OFFERING_CREATED',
            user=self.request.user,
            request=self.request,
            resource_type='academics.CourseOffering',
            resource_id=str(offering.pk),
            details=f"Created offering for '{offering.course.code}' in '{offering.academic_year.name}'."
        )
        messages.success(self.request, f"Course offering created successfully.")
        return response
