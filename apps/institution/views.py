"""
Views for institutional governance: departments, programs, versioned VTU regulation schemes,
cohorts (batches), and official verification workflows.
"""

from datetime import date
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import ListView, DetailView, CreateView, UpdateView, View
from django.urls import reverse_lazy, reverse
from django.shortcuts import get_object_or_404, redirect
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from .models import (
    Department, Program, AcademicYear, AcademicRegulationScheme,
    Cohort, Section, VerificationStatus, OutcomeFrameworkType
)
from .forms import AcademicRegulationSchemeForm, CohortForm
from apps.accounts.permissions import RoleRequiredMixin, has_role
from apps.accounts.models import Role, AuditEvent


# =========================================================================
# Department & Program Views
# =========================================================================

class DepartmentListView(LoginRequiredMixin, ListView):
    model = Department
    template_name = 'institution/department_list.html'
    context_object_name = 'departments'

    def get_queryset(self):
        return Department.objects.prefetch_related('programs', 'members').order_by('code')


class DepartmentDetailView(LoginRequiredMixin, DetailView):
    model = Department
    template_name = 'institution/department_detail.html'
    context_object_name = 'department'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        dept = self.object
        context['programs'] = dept.programs.filter(is_active=True).prefetch_related('cohorts')
        context['faculty_members'] = dept.members.filter(user__is_active=True)
        return context


class ProgramListView(LoginRequiredMixin, ListView):
    model = Program
    template_name = 'institution/program_list.html'
    context_object_name = 'programs'

    def get_queryset(self):
        return Program.objects.select_related('department').prefetch_related('semesters').order_by('code')


# =========================================================================
# Academic Regulation Scheme Views (11-PO and 12-PO Governance)
# =========================================================================

class SchemeListView(LoginRequiredMixin, ListView):
    model = AcademicRegulationScheme
    template_name = 'institution/scheme_list.html'
    context_object_name = 'schemes'

    def get_queryset(self):
        return AcademicRegulationScheme.objects.prefetch_related('cohorts').order_by('-scheme_year')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['framework_11_count'] = AcademicRegulationScheme.objects.filter(
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_11_PO
        ).count()
        context['framework_12_count'] = AcademicRegulationScheme.objects.filter(
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_12_PO
        ).count()
        context['can_manage_schemes'] = has_role(
            self.request.user, Role.SUPER_ADMIN, Role.PRINCIPAL, Role.IQAC_NBA
        )
        return context


class SchemeDetailView(LoginRequiredMixin, DetailView):
    model = AcademicRegulationScheme
    template_name = 'institution/scheme_detail.html'
    context_object_name = 'scheme'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['cohorts'] = self.object.cohorts.select_related('program', 'admission_academic_year').all()
        context['can_manage_schemes'] = has_role(
            self.request.user, Role.SUPER_ADMIN, Role.PRINCIPAL, Role.IQAC_NBA
        )
        return context


class SchemeCreateView(RoleRequiredMixin, CreateView):
    model = AcademicRegulationScheme
    form_class = AcademicRegulationSchemeForm
    template_name = 'institution/scheme_form.html'
    success_url = reverse_lazy('institution:scheme_list')
    allowed_roles = (Role.SUPER_ADMIN, Role.PRINCIPAL, Role.IQAC_NBA)

    def form_valid(self, form):
        response = super().form_valid(form)
        scheme = self.object
        AuditEvent.log(
            action='SCHEME_CREATED',
            user=self.request.user,
            request=self.request,
            resource_type='institution.AcademicRegulationScheme',
            resource_id=str(scheme.pk),
            details=f"Created regulation scheme '{scheme.name}' [{scheme.po_count} POs]."
        )
        messages.success(self.request, f"Regulation scheme '{scheme.name}' created successfully.")
        return response


class SchemeUpdateView(RoleRequiredMixin, UpdateView):
    model = AcademicRegulationScheme
    form_class = AcademicRegulationSchemeForm
    template_name = 'institution/scheme_form.html'
    allowed_roles = (Role.SUPER_ADMIN, Role.PRINCIPAL, Role.IQAC_NBA)

    def get_success_url(self):
        return reverse('institution:scheme_detail', kwargs={'pk': self.object.pk})

    def form_valid(self, form):
        response = super().form_valid(form)
        scheme = self.object
        AuditEvent.log(
            action='SCHEME_UPDATED',
            user=self.request.user,
            request=self.request,
            resource_type='institution.AcademicRegulationScheme',
            resource_id=str(scheme.pk),
            details=f"Updated regulation scheme '{scheme.name}'."
        )
        messages.success(self.request, f"Regulation scheme '{scheme.name}' updated successfully.")
        return response


class SchemeVerifyView(RoleRequiredMixin, View):
    """
    Action view to certify and verify a regulation scheme against official university documents.
    """
    allowed_roles = (Role.SUPER_ADMIN, Role.PRINCIPAL, Role.IQAC_NBA)

    def post(self, request, pk):
        scheme = get_object_or_404(AcademicRegulationScheme, pk=pk)
        scheme.verification_status = VerificationStatus.VERIFIED
        scheme.verified_by = request.user
        scheme.verification_date = date.today()
        scheme.verification_remarks = request.POST.get(
            'remarks', f"Verified by {request.user.get_full_name() or request.user.username} on {date.today()}."
        )
        scheme.save()

        AuditEvent.log(
            action='SCHEME_VERIFIED',
            user=request.user,
            request=request,
            resource_type='institution.AcademicRegulationScheme',
            resource_id=str(scheme.pk),
            details=f"Certified regulation scheme '{scheme.name}' as VERIFIED against official source documents."
        )
        messages.success(request, f"Scheme '{scheme.name}' officially marked as VERIFIED.")
        return redirect('institution:scheme_detail', pk=scheme.pk)


# =========================================================================
# Cohort (Batch) & Section Views
# =========================================================================

class CohortListView(LoginRequiredMixin, ListView):
    model = Cohort
    template_name = 'institution/cohort_list.html'
    context_object_name = 'cohorts'

    def get_queryset(self):
        qs = Cohort.objects.select_related(
            'program', 'admission_academic_year', 'regulation_scheme'
        ).prefetch_related('sections').order_by('-admission_academic_year__start_date', 'program__code')

        ay_filter = self.request.GET.get('academic_year', '').strip()
        scheme_filter = self.request.GET.get('scheme', '').strip()

        if ay_filter:
            qs = qs.filter(admission_academic_year_id=ay_filter)
        if scheme_filter:
            qs = qs.filter(regulation_scheme_id=scheme_filter)

        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['academic_years'] = AcademicYear.objects.all()
        context['schemes'] = AcademicRegulationScheme.objects.all()
        context['selected_ay'] = self.request.GET.get('academic_year', '')
        context['selected_scheme'] = self.request.GET.get('scheme', '')
        context['can_manage_cohorts'] = has_role(
            self.request.user, Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD
        )
        return context


class CohortDetailView(LoginRequiredMixin, DetailView):
    model = Cohort
    template_name = 'institution/cohort_detail.html'
    context_object_name = 'cohort'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['sections'] = self.object.sections.select_related('semester', 'academic_year').all()
        return context


class CohortCreateView(RoleRequiredMixin, CreateView):
    model = Cohort
    form_class = CohortForm
    template_name = 'institution/cohort_form.html'
    success_url = reverse_lazy('institution:cohort_list')
    allowed_roles = (Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD)

    def form_valid(self, form):
        response = super().form_valid(form)
        cohort = self.object
        AuditEvent.log(
            action='COHORT_CREATED',
            user=self.request.user,
            request=self.request,
            resource_type='institution.Cohort',
            resource_id=str(cohort.pk),
            details=f"Created cohort '{cohort.name}' tied to '{cohort.regulation_scheme.name}' ({cohort.po_count} POs)."
        )
        messages.success(self.request, f"Cohort '{cohort.name}' created and permanently linked to scheme.")
        return response
