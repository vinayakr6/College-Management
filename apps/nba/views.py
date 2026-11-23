"""
Views for NBA Accreditation, IQAC Evidence Readiness, and SAR Reporting.
Implements:
- NBA & IQAC executive dashboard with readiness progress across all 10 criteria
- Accreditation cycle management (Tier-I / Tier-II, VTU Scheme, CAY)
- Evidence readiness matrix with verification workflows
- Traceable attainment dashboards with drill-down formula lineage
- Automated NBA SAR Criterion 3 generation with 11-PO / 12-PO framework coexistence
- Versioned SAR snapshots, printable formatting, and CSV exports
- Multi-step authorized human peer-review workflows (HOD, IQAC, Principal)
"""

from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from django.views.generic import ListView, DetailView, CreateView, UpdateView, TemplateView, View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy, reverse
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages
from django.http import HttpResponse, JsonResponse

from apps.accounts.permissions import RoleRequiredMixin
from apps.accounts.models import Role, log_audit_event
from apps.institution.models import (
    Program, AcademicRegulationScheme, AcademicYear, OutcomeFrameworkType
)
from apps.academics.models import Course, CourseOffering
from apps.obe.models import CourseAttainmentRun, OBEAttainmentPolicy
from .models import (
    NBACycle, NBACriterion, NBASubCriterion, EvidenceReadinessItem,
    ReadinessStatus, SARDraftSnapshot, SARPeerReview, ReviewAction,
    SARSnapshotStatus, SARCriterionType, AccreditationTier
)
from .forms import (
    NBACycleForm, EvidenceReadinessStatusForm, SARDraftCreateForm,
    SARPeerReviewForm, TraceableAttainmentFilterForm
)
from .services.sar_engine import generate_criterion_3_payload
from .services.readiness_engine import compute_cycle_readiness
from .services.export_service import export_sar_table_csv


class NBADashboardView(LoginRequiredMixin, TemplateView):
    """
    Accreditation Management & IQAC Executive Dashboard.
    Presents high-level readiness meters across all 10 NBA Criteria,
    active cycles, recent SAR drafts, and data gap warnings.
    """
    template_name = 'nba/dashboard.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        cycles = NBACycle.objects.all().select_related('program', 'scheme', 'cay_academic_year')
        ctx['cycles'] = cycles
        ctx['total_cycles'] = cycles.count()

        # Selected Cycle (default to first active or latest)
        cycle_id = self.request.GET.get('cycle')
        selected_cycle = None
        if cycle_id:
            selected_cycle = cycles.filter(pk=cycle_id).first()
        if not selected_cycle:
            selected_cycle = cycles.first()

        ctx['selected_cycle'] = selected_cycle

        if selected_cycle:
            overall_stats, criteria_breakdown = compute_cycle_readiness(selected_cycle)
            ctx['overall_stats'] = overall_stats
            ctx['criteria_breakdown'] = criteria_breakdown
            ctx['recent_snapshots'] = selected_cycle.sar_snapshots.all().order_by('-version')[:5]
        else:
            ctx['overall_stats'] = None
            ctx['criteria_breakdown'] = []
            ctx['recent_snapshots'] = []

        ctx['recent_reviews'] = SARPeerReview.objects.all().select_related(
            'snapshot__cycle__program', 'reviewer'
        ).order_by('-created_at')[:5]

        return ctx


class NBACycleListView(LoginRequiredMixin, ListView):
    model = NBACycle
    template_name = 'nba/cycle_list.html'
    context_object_name = 'cycles'

    def get_queryset(self):
        return super().get_queryset().select_related(
            'program', 'scheme', 'cay_academic_year', 'coordinator'
        )


class NBACycleCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA]
    model = NBACycle
    form_class = NBACycleForm
    template_name = 'nba/cycle_form.html'
    success_url = reverse_lazy('nba:cycle_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        # Automatically populate standard checklist items from sub-criteria
        sub_criteria = NBASubCriterion.objects.filter(criterion__tier=self.object.tier)
        for sc in sub_criteria:
            EvidenceReadinessItem.objects.create(
                cycle=self.object,
                sub_criterion=sc,
                title=f"Evidence for {sc.code}: {sc.title}",
                is_mandatory=True,
                status=ReadinessStatus.MISSING
            )

        log_audit_event(
            action='CREATE',
            model_name='NBACycle',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Created NBA Cycle: {self.object.name} [{self.object.get_tier_display()}]"
        )
        messages.success(self.request, f"NBA Cycle '{self.object.name}' created with default criteria checklist.")
        return response


class NBACycleDetailView(LoginRequiredMixin, DetailView):
    model = NBACycle
    template_name = 'nba/cycle_detail.html'
    context_object_name = 'cycle'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        overall_stats, criteria_breakdown = compute_cycle_readiness(self.object)
        ctx['overall_stats'] = overall_stats
        ctx['criteria_breakdown'] = criteria_breakdown
        ctx['snapshots'] = self.object.sar_snapshots.all().order_by('-version')
        return ctx


class NBACycleUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA]
    model = NBACycle
    form_class = NBACycleForm
    template_name = 'nba/cycle_form.html'

    def get_success_url(self):
        return reverse('nba:cycle_detail', kwargs={'pk': self.object.pk})

    def form_valid(self, form):
        response = super().form_valid(form)
        log_audit_event(
            action='UPDATE',
            model_name='NBACycle',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Updated NBA Cycle: {self.object.name}"
        )
        messages.success(self.request, f"NBA Cycle '{self.object.name}' updated successfully.")
        return response


class EvidenceReadinessMatrixView(LoginRequiredMixin, TemplateView):
    """
    Matrix view showing all 10 NBA criteria and discrete evidence checklist items
    with status, scores, linked evidence, and review actions.
    """
    template_name = 'nba/readiness_matrix.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        cycle_id = self.kwargs.get('cycle_id')
        cycle = get_object_or_404(NBACycle, pk=cycle_id)
        ctx['cycle'] = cycle

        # Optional criterion filter
        crit_num = self.request.GET.get('criterion')
        items = EvidenceReadinessItem.objects.filter(cycle=cycle).select_related(
            'sub_criterion__criterion', 'verified_by'
        ).prefetch_related('linked_evidence_records')

        if crit_num:
            items = items.filter(sub_criterion__criterion__criterion_number=crit_num)

        ctx['items'] = items
        ctx['selected_criterion'] = crit_num
        ctx['criteria'] = NBACriterion.objects.filter(tier=cycle.tier).order_by('criterion_number')

        overall_stats, criteria_breakdown = compute_cycle_readiness(cycle)
        ctx['overall_stats'] = overall_stats
        ctx['criteria_breakdown'] = criteria_breakdown
        return ctx


class UpdateReadinessItemStatusView(RoleRequiredMixin, View):
    """
    Updates the verification status and readiness score of an EvidenceReadinessItem.
    """
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA, Role.FACULTY]

    def post(self, request, pk):
        item = get_object_or_404(EvidenceReadinessItem, pk=pk)
        new_status = request.POST.get('status')
        score = request.POST.get('readiness_score')
        notes = request.POST.get('notes', '')

        if new_status in ReadinessStatus.values:
            item.status = new_status
            if new_status == ReadinessStatus.VERIFIED:
                item.verified_by = request.user
                item.verified_at = timezone.now()
                if not score or int(score) == 0:
                    item.readiness_score = 100
            elif new_status == ReadinessStatus.MISSING:
                item.readiness_score = 0

        if score:
            try:
                item.readiness_score = max(0, min(100, int(score)))
            except ValueError:
                pass

        if notes:
            item.notes = notes

        item.save()

        log_audit_event(
            action='UPDATE',
            model_name='EvidenceReadinessItem',
            object_id=str(item.pk),
            object_repr=str(item),
            user=request.user,
            details=f"Updated readiness item to {item.get_status_display()} ({item.readiness_score}%)"
        )
        messages.success(request, f"Updated evidence checklist item: '{item.title}'.")
        return redirect('nba:readiness_matrix', cycle_id=item.cycle_id)


class TraceableAttainmentDashboardView(LoginRequiredMixin, TemplateView):
    """
    Multi-dimensional filterable attainment dashboard.
    Visualizes direct assessment contributions, indirect exit surveys,
    and program-level outcome matrices with complete mathematical traceability.
    """
    template_name = 'nba/attainment_dashboard.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        form = TraceableAttainmentFilterForm(self.request.GET)
        ctx['filter_form'] = form

        program_id = self.request.GET.get('program')
        scheme_id = self.request.GET.get('scheme')
        framework = self.request.GET.get('framework')
        academic_year_id = self.request.GET.get('academic_year')
        course_id = self.request.GET.get('course')

        runs_qs = CourseAttainmentRun.objects.filter(is_latest=True).select_related(
            'course_offering__course',
            'course_offering__academic_year',
            'course_offering__semester',
            'course_offering__section',
            'policy'
        )

        if program_id:
            runs_qs = runs_qs.filter(course_offering__course__department__programs__id=program_id)
        if scheme_id:
            runs_qs = runs_qs.filter(course_offering__course__scheme_id=scheme_id)
        if framework:
            runs_qs = runs_qs.filter(course_offering__course__scheme__outcome_framework=framework)
        if academic_year_id:
            runs_qs = runs_qs.filter(course_offering__academic_year_id=academic_year_id)
        if course_id:
            runs_qs = runs_qs.filter(course_offering__course_id=course_id)

        ctx['attainment_runs'] = runs_qs.order_by('-course_offering__academic_year__start_date', 'course_offering__course__code')

        # Overall summary stats
        ctx['total_runs'] = runs_qs.count()
        ctx['approved_runs'] = runs_qs.filter(status='APPROVED').count()

        # Check for courses lacking attainment
        courses_qs = Course.objects.filter(is_active=True)
        if scheme_id:
            courses_qs = courses_qs.filter(scheme_id=scheme_id)
        if program_id:
            courses_qs = courses_qs.filter(department__programs__id=program_id)

        evaluated_course_ids = runs_qs.values_list('course_offering__course_id', flat=True).distinct()
        missing_courses = courses_qs.exclude(id__in=evaluated_course_ids)
        ctx['missing_courses'] = missing_courses

        return ctx


class SARCriterion3GenerateView(RoleRequiredMixin, View):
    """
    Generates a new, versioned SARDraftSnapshot for Criterion 3 using sar_engine.
    Retains immutable historical snapshots and never overwrites approved ones.
    """
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA]

    def post(self, request, cycle_id):
        cycle = get_object_or_404(NBACycle, pk=cycle_id)

        with transaction.atomic():
            # Determine next version
            latest = SARDraftSnapshot.objects.filter(
                cycle=cycle,
                criterion_type=SARCriterionType.CRITERION_3
            ).order_by('-version').first()

            next_version = (latest.version + 1) if latest else 1

            # Compile payload using verified SAR Engine
            table_data, warnings, traceability = generate_criterion_3_payload(cycle)

            title = request.POST.get('title') or f"SAR Criterion 3 Official Report - {cycle.program.code} ({cycle.cay_academic_year.name})"

            snapshot = SARDraftSnapshot.objects.create(
                cycle=cycle,
                criterion_type=SARCriterionType.CRITERION_3,
                title=title,
                version=next_version,
                status=SARSnapshotStatus.DRAFT,
                is_locked=False,
                table_data=table_data,
                missing_data_warnings=warnings,
                traceability_summary=traceability,
                created_by=request.user
            )

            log_audit_event(
                action='CREATE',
                model_name='SARDraftSnapshot',
                object_id=str(snapshot.pk),
                object_repr=str(snapshot),
                user=request.user,
                details=f"Generated SAR Criterion 3 Draft v{snapshot.version} for cycle {cycle.name}"
            )

        messages.success(
            request,
            f"SAR Criterion 3 Report Draft v{snapshot.version} generated successfully! "
            f"Identified {len(warnings)} data gap warning(s)."
        )
        return redirect('nba:sar_detail', pk=snapshot.pk)


class SARDraftDetailView(LoginRequiredMixin, DetailView):
    """
    Renders official NBA Criterion 3 Self-Assessment Report tables:
    Table 3.1.1, Table 3.1.2, Table 3.1.3, Table 3.2.2, Table 3.3.2.
    Displays missing data warnings, traceability metadata, and peer review history.
    """
    model = SARDraftSnapshot
    template_name = 'nba/sar_detail.html'
    context_object_name = 'snapshot'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['table_data'] = self.object.table_data or {}
        ctx['warnings'] = self.object.missing_data_warnings or []
        ctx['traceability'] = self.object.traceability_summary or {}
        ctx['peer_reviews'] = self.object.peer_reviews.all().select_related('reviewer').order_by('-created_at')
        ctx['review_form'] = SARPeerReviewForm()
        return ctx


class SARPeerReviewView(RoleRequiredMixin, View):
    """
    Multi-stage human peer-review workflow for SAR Snapshots:
    - Faculty/Coordinator -> DRAFT
    - HOD Endorsement -> HOD_APPROVED
    - IQAC Review -> IQAC_APPROVED
    - Principal Approval / Freeze -> FROZEN_LOCKED
    """
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA]

    def post(self, request, pk):
        snapshot = get_object_or_404(SARDraftSnapshot, pk=pk)

        if snapshot.is_locked:
            messages.error(request, "This SAR snapshot is permanently locked and cannot receive further status modifications.")
            return redirect('nba:sar_detail', pk=snapshot.pk)

        form = SARPeerReviewForm(request.POST)
        if not form.is_valid():
            for error in form.errors.values():
                messages.error(request, error)
            return redirect('nba:sar_detail', pk=snapshot.pk)

        action = form.cleaned_data['action']
        comments = form.cleaned_data['comments']
        user_role = getattr(request.user.profile, 'role', Role.FACULTY)

        with transaction.atomic():
            # Update Snapshot status based on action
            if action == ReviewAction.REQUEST_CHANGES:
                snapshot.status = SARSnapshotStatus.DRAFT
                msg_status = "Changes requested. Status reset to Draft."
            elif action == ReviewAction.ENDORSE:
                snapshot.status = SARSnapshotStatus.HOD_APPROVED
                msg_status = "Endorsed by HOD/Coordinator."
            elif action == ReviewAction.APPROVE:
                if user_role == Role.PRINCIPAL or user_role == Role.SUPER_ADMIN:
                    snapshot.status = SARSnapshotStatus.PRINCIPAL_APPROVED
                else:
                    snapshot.status = SARSnapshotStatus.IQAC_APPROVED
                msg_status = "Approved for accreditation submission."
            elif action == ReviewAction.FREEZE:
                if user_role not in [Role.PRINCIPAL, Role.SUPER_ADMIN, Role.IQAC_NBA]:
                    messages.error(request, "Only the Principal or IQAC Head can lock/freeze an accreditation snapshot.")
                    return redirect('nba:sar_detail', pk=snapshot.pk)
                snapshot.freeze(request.user)
                msg_status = "Snapshot permanently locked and frozen for SAR submission."

            snapshot.save()

            SARPeerReview.objects.create(
                snapshot=snapshot,
                reviewer=request.user,
                reviewer_role=user_role,
                action=action,
                comments=comments
            )

            log_audit_event(
                action='REVIEW',
                model_name='SARDraftSnapshot',
                object_id=str(snapshot.pk),
                object_repr=str(snapshot),
                user=request.user,
                details=f"Peer review action '{action}' performed: {comments[:80]}"
            )

        messages.success(request, f"Peer review logged successfully! {msg_status}")
        return redirect('nba:sar_detail', pk=snapshot.pk)


class SARDraftExportCSVView(LoginRequiredMixin, View):
    """
    Exports SAR tables or missing data warning logs to CSV.
    """
    def get(self, request, pk, table_name):
        snapshot = get_object_or_404(SARDraftSnapshot, pk=pk)
        return export_sar_table_csv(snapshot, table_name)


class MissingDataAuditView(LoginRequiredMixin, TemplateView):
    """
    Diagnostic view identifying all gaps across courses, outcomes,
    marks, and surveys that prevent 100% NBA readiness.
    """
    template_name = 'nba/missing_data_audit.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        cycle_id = self.request.GET.get('cycle')
        selected_cycle = None
        cycles = NBACycle.objects.all().select_related('program', 'scheme', 'cay_academic_year')
        ctx['cycles'] = cycles

        if cycle_id:
            selected_cycle = cycles.filter(pk=cycle_id).first()
        if not selected_cycle:
            selected_cycle = cycles.first()

        ctx['selected_cycle'] = selected_cycle

        if selected_cycle:
            _, warnings, _ = generate_criterion_3_payload(selected_cycle)
            ctx['warnings'] = warnings
            ctx['critical_count'] = sum(1 for w in warnings if w.get('severity') == 'CRITICAL')
            ctx['warning_count'] = sum(1 for w in warnings if w.get('severity') == 'WARNING')
        else:
            ctx['warnings'] = []
            ctx['critical_count'] = 0
            ctx['warning_count'] = 0

        return ctx
