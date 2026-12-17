import csv
from decimal import Decimal
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.views.generic import ListView, DetailView, CreateView, UpdateView, TemplateView, View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy, reverse
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from apps.accounts.permissions import RoleRequiredMixin
from apps.accounts.models import Role, log_audit_event
from apps.institution.models import Program, AcademicRegulationScheme, Cohort, OutcomeFrameworkType
from apps.academics.models import Course, CourseOffering
from .models import (
    ProgramEducationalObjective, ProgramSpecificOutcome, ProgramOutcome,
    CourseOutcome, COPOMapping, OBEAttainmentPolicy, CourseAttainmentRun,
    NBAEvidenceRecord, BloomTaxonomyLevel, MappingLevel, AttainmentRunStatus
)
from .forms import (
    PEOForm, PSOForm, ProgramOutcomeForm, CourseOutcomeForm,
    COPOMappingForm, OBEAttainmentPolicyForm, NBAEvidenceRecordForm, NBAEvidenceReviewForm
)


class OBEDashboardView(LoginRequiredMixin, TemplateView):
    """
    Overview landing page for Outcome-Based Education (OBE) & NBA Accreditation.
    Visualizes framework coexistence (11-PO vs 12-PO) and overall program outcomes.
    """
    template_name = 'obe/dashboard.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        profile = getattr(user, 'profile', None)

        ctx['programs'] = Program.objects.filter(is_active=True).order_by('code')
        ctx['schemes'] = AcademicRegulationScheme.objects.all().order_by('-scheme_year')

        # Framework counts
        ctx['po_12_count'] = ProgramOutcome.objects.filter(framework_type=OutcomeFrameworkType.FRAMEWORK_12_PO).count()
        ctx['po_11_count'] = ProgramOutcome.objects.filter(framework_type=OutcomeFrameworkType.FRAMEWORK_11_PO).count()

        # Overall entities
        ctx['total_peos'] = ProgramEducationalObjective.objects.filter(is_active=True).count()
        ctx['total_psos'] = ProgramSpecificOutcome.objects.filter(is_active=True).count()
        ctx['total_cos'] = CourseOutcome.objects.filter(is_active=True).count()
        ctx['total_mappings'] = COPOMapping.objects.filter(correlation_level__gt=0).count()
        ctx['attainment_runs_count'] = CourseAttainmentRun.objects.filter(is_latest=True).count()
        ctx['evidence_count'] = NBAEvidenceRecord.objects.count()

        # Recent runs
        ctx['recent_runs'] = CourseAttainmentRun.objects.filter(is_latest=True).select_related(
            'course_offering__course', 'course_offering__section', 'policy'
        ).order_by('-calculated_at')[:6]

        return ctx


class PEOListView(LoginRequiredMixin, ListView):
    model = ProgramEducationalObjective
    template_name = 'obe/peo_list.html'
    context_object_name = 'peos'

    def get_queryset(self):
        qs = super().get_queryset().select_related('program')
        prog_id = self.request.GET.get('program')
        if prog_id:
            qs = qs.filter(program_id=prog_id)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['programs'] = Program.objects.filter(is_active=True)
        ctx['selected_program'] = self.request.GET.get('program')
        return ctx


class PEOCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA]
    model = ProgramEducationalObjective
    form_class = PEOForm
    template_name = 'obe/peo_form.html'
    success_url = reverse_lazy('obe:peo_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='ProgramEducationalObjective',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Created PEO: {self.object.code} for program {self.object.program.code}"
        )
        messages.success(self.request, f"PEO '{self.object.code}' created successfully.")
        return response


class PEOUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA]
    model = ProgramEducationalObjective
    form_class = PEOForm
    template_name = 'obe/peo_form.html'
    success_url = reverse_lazy('obe:peo_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        log_audit_event(
            action='UPDATE',
            model_name='ProgramEducationalObjective',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Updated PEO: {self.object.code}"
        )
        messages.success(self.request, f"PEO '{self.object.code}' updated.")
        return response


class PSOListView(LoginRequiredMixin, ListView):
    model = ProgramSpecificOutcome
    template_name = 'obe/pso_list.html'
    context_object_name = 'psos'

    def get_queryset(self):
        qs = super().get_queryset().select_related('program')
        prog_id = self.request.GET.get('program')
        if prog_id:
            qs = qs.filter(program_id=prog_id)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['programs'] = Program.objects.filter(is_active=True)
        ctx['selected_program'] = self.request.GET.get('program')
        return ctx


class PSOCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA]
    model = ProgramSpecificOutcome
    form_class = PSOForm
    template_name = 'obe/pso_form.html'
    success_url = reverse_lazy('obe:pso_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='ProgramSpecificOutcome',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Created PSO: {self.object.code} for program {self.object.program.code}"
        )
        messages.success(self.request, f"PSO '{self.object.code}' created.")
        return response


class PSOUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA]
    model = ProgramSpecificOutcome
    form_class = PSOForm
    template_name = 'obe/pso_form.html'
    success_url = reverse_lazy('obe:pso_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        log_audit_event(
            action='UPDATE',
            model_name='ProgramSpecificOutcome',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Updated PSO: {self.object.code}"
        )
        messages.success(self.request, f"PSO '{self.object.code}' updated.")
        return response


class ProgramOutcomeListView(LoginRequiredMixin, TemplateView):
    """
    Displays official Program Outcomes side-by-side, enforcing clean coexistence
    between the 12-PO framework (pre-2025 schemes) and the 11-PO framework (2025 onwards).
    """
    template_name = 'obe/po_list.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['pos_12'] = ProgramOutcome.objects.filter(framework_type=OutcomeFrameworkType.FRAMEWORK_12_PO).order_by('number')
        ctx['pos_11'] = ProgramOutcome.objects.filter(framework_type=OutcomeFrameworkType.FRAMEWORK_11_PO).order_by('number')
        return ctx


class CourseCOListView(LoginRequiredMixin, TemplateView):
    """
    Lists all Course Outcomes (COs) for a specific Course catalogue item.
    """
    template_name = 'obe/co_list.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        course = get_object_or_404(Course, pk=self.kwargs['course_id'])
        ctx['course'] = course
        ctx['cos'] = course.course_outcomes.all().order_by('number')
        return ctx


class CourseCOCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.FACULTY, Role.IQAC_NBA]
    model = CourseOutcome
    form_class = CourseOutcomeForm
    template_name = 'obe/co_form.html'

    def get_initial(self):
        initial = super().get_initial()
        if 'course_id' in self.kwargs:
            initial['course'] = self.kwargs['course_id']
        return initial

    def form_valid(self, form):
        response = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='CourseOutcome',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Created {self.object.code} for course {self.object.course.code}"
        )
        messages.success(self.request, f"Course Outcome '{self.object.code}' created.")
        return response

    def get_success_url(self):
        return reverse('obe:co_list', kwargs={'course_id': self.object.course.pk})


class CourseCOUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.FACULTY, Role.IQAC_NBA]
    model = CourseOutcome
    form_class = CourseOutcomeForm
    template_name = 'obe/co_form.html'

    def form_valid(self, form):
        response = super().form_valid(form)
        log_audit_event(
            action='UPDATE',
            model_name='CourseOutcome',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Updated Course Outcome {self.object.code} for {self.object.course.code}"
        )
        messages.success(self.request, f"Course Outcome '{self.object.code}' updated.")
        return response

    def get_success_url(self):
        return reverse('obe:co_list', kwargs={'course_id': self.object.course.pk})


class COPOMatrixView(LoginRequiredMixin, TemplateView):
    """
    Interactive CO-PO and CO-PSO Articulation Matrix for a Course.
    Renders an editable grid showing correlation levels (1, 2, 3, or -) and column averages.
    Ensures that 11-PO courses only map to PO1-PO11, and 12-PO courses map to PO1-PO12.
    """
    template_name = 'obe/co_po_matrix.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        course = get_object_or_404(Course, pk=self.kwargs['course_id'])
        scheme = course.scheme
        framework = scheme.outcome_framework if scheme else OutcomeFrameworkType.FRAMEWORK_12_PO

        pos = ProgramOutcome.objects.filter(framework_type=framework).order_by('number')
        selected_prog_id = self.request.GET.get('program', '').strip()
        if selected_prog_id:
            psos = ProgramSpecificOutcome.objects.filter(
                program_id=selected_prog_id, is_active=True
            ).order_by('order')
        else:
            psos = ProgramSpecificOutcome.objects.filter(
                Q(program__department=course.department) | Q(program__curriculum_courses__course=course),
                is_active=True
            ).distinct().order_by('program__code', 'order')
        cos = course.course_outcomes.filter(is_active=True).order_by('number')

        # Load existing mappings into a lookup table: (co_id, 'PO', po_id) or (co_id, 'PSO', pso_id)
        existing_mappings = COPOMapping.objects.filter(course_outcome__in=cos)
        mapping_dict = {}
        justification_dict = {}

        for m in existing_mappings:
            if m.program_outcome:
                key = (m.course_outcome_id, 'PO', m.program_outcome_id)
            else:
                key = (m.course_outcome_id, 'PSO', m.program_specific_outcome_id)
            mapping_dict[key] = m.correlation_level
            justification_dict[key] = m.justification

        # Build grid rows
        matrix_rows = []
        for co in cos:
            po_cells = []
            for po in pos:
                lvl = mapping_dict.get((co.id, 'PO', po.id), 0)
                just = justification_dict.get((co.id, 'PO', po.id), '')
                po_cells.append({'po': po, 'level': lvl, 'justification': just})

            pso_cells = []
            for pso in psos:
                lvl = mapping_dict.get((co.id, 'PSO', pso.id), 0)
                just = justification_dict.get((co.id, 'PSO', pso.id), '')
                pso_cells.append({'pso': pso, 'level': lvl, 'justification': just})

            matrix_rows.append({
                'co': co,
                'po_cells': po_cells,
                'pso_cells': pso_cells,
            })

        # Calculate Column Averages (only over mapped cells > 0)
        po_averages = []
        for po in pos:
            levels = [mapping_dict.get((co.id, 'PO', po.id), 0) for co in cos if mapping_dict.get((co.id, 'PO', po.id), 0) > 0]
            avg = round(sum(levels) / len(levels), 2) if levels else '-'
            po_averages.append({'po': po, 'avg': avg})

        pso_averages = []
        for pso in psos:
            levels = [mapping_dict.get((co.id, 'PSO', pso.id), 0) for co in cos if mapping_dict.get((co.id, 'PSO', pso.id), 0) > 0]
            avg = round(sum(levels) / len(levels), 2) if levels else '-'
            pso_averages.append({'pso': pso, 'avg': avg})

        ctx.update({
            'course': course,
            'scheme': scheme,
            'framework': framework,
            'pos': pos,
            'psos': psos,
            'cos': cos,
            'matrix_rows': matrix_rows,
            'po_averages': po_averages,
            'pso_averages': pso_averages,
            'can_edit': self.request.user.profile.role in [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.FACULTY, Role.IQAC_NBA],
        })
        return ctx


class UpdateCOPOMappingView(RoleRequiredMixin, View):
    """
    Inline or form-based updating of a single cell in the CO-PO Articulation Matrix.
    """
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.FACULTY, Role.IQAC_NBA]

    def post(self, request, *args, **kwargs):
        co_id = request.POST.get('co_id')
        target_type = request.POST.get('target_type') # 'PO' or 'PSO'
        target_id = request.POST.get('target_id')
        correlation_level = int(request.POST.get('correlation_level', 0))
        justification = request.POST.get('justification', '').strip()

        co = get_object_or_404(CourseOutcome, pk=co_id)

        if target_type == 'PO':
            po = get_object_or_404(ProgramOutcome, pk=target_id)
            mapping, created = COPOMapping.objects.update_or_create(
                course_outcome=co,
                program_outcome=po,
                defaults={
                    'correlation_level': correlation_level,
                    'justification': justification,
                }
            )
        else:
            pso = get_object_or_404(ProgramSpecificOutcome, pk=target_id)
            mapping, created = COPOMapping.objects.update_or_create(
                course_outcome=co,
                program_specific_outcome=pso,
                defaults={
                    'correlation_level': correlation_level,
                    'justification': justification,
                }
            )

        messages.success(request, f"Updated articulation for {co.code} &rarr; {mapping}.")
        return redirect('obe:copo_matrix', course_id=co.course.pk)


class OBEPolicyListView(RoleRequiredMixin, ListView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA]
    model = OBEAttainmentPolicy
    template_name = 'obe/policy_list.html'
    context_object_name = 'policies'


class OBEPolicyCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA]
    model = OBEAttainmentPolicy
    form_class = OBEAttainmentPolicyForm
    template_name = 'obe/policy_form.html'
    success_url = reverse_lazy('obe:policy_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='OBEAttainmentPolicy',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Created OBE Attainment Policy: {self.object.name}"
        )
        messages.success(self.request, f"OBE Attainment Policy '{self.object.name}' created.")
        return response


class OBEPolicyUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA]
    model = OBEAttainmentPolicy
    form_class = OBEAttainmentPolicyForm
    template_name = 'obe/policy_form.html'
    success_url = reverse_lazy('obe:policy_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        log_audit_event(
            action='UPDATE',
            model_name='OBEAttainmentPolicy',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Updated OBE Attainment Policy: {self.object.name}"
        )
        messages.success(self.request, f"OBE Attainment Policy '{self.object.name}' updated.")
        return response


class AttainmentRunListView(LoginRequiredMixin, ListView):
    model = CourseAttainmentRun
    template_name = 'obe/attainment_list.html'
    context_object_name = 'runs'

    def get_queryset(self):
        qs = CourseAttainmentRun.objects.filter(is_latest=True).select_related(
            'course_offering__course', 'course_offering__semester', 'course_offering__section', 'policy'
        )
        course_id = self.request.GET.get('course')
        if course_id:
            qs = qs.filter(course_offering__course_id=course_id)
        return qs.order_by('-calculated_at')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['courses'] = Course.objects.all().order_by('code')
        ctx['offerings'] = CourseOffering.objects.filter(is_active=True).select_related('course', 'section')
        return ctx


class CalculateCourseAttainmentView(RoleRequiredMixin, View):
    """
    Executes or recalculates formal OBE attainment for a CourseOffering.
    If modifying an approved run, increments the version number and retains historical runs!
    """
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.FACULTY, Role.IQAC_NBA]

    def post(self, request, offering_id, *args, **kwargs):
        offering = get_object_or_404(CourseOffering, pk=offering_id)
        policy = OBEAttainmentPolicy.get_policy_for_scheme(offering.course.scheme)

        # Check existing latest run
        existing_run = CourseAttainmentRun.objects.filter(
            course_offering=offering,
            is_latest=True
        ).first()

        new_version = (existing_run.version + 1) if existing_run else 1

        with transaction.atomic():
            if existing_run and existing_run.status in [AttainmentRunStatus.APPROVED, AttainmentRunStatus.FROZEN]:
                # Archive existing approved run
                existing_run.is_latest = False
                existing_run.save()

            run = CourseAttainmentRun.objects.create(
                course_offering=offering,
                policy=policy,
                version=new_version,
                is_latest=True,
                status=AttainmentRunStatus.DRAFT,
                calculated_by=request.user
            )

            # Compute attainment
            success, msg = run.calculate_attainment()
            if not success:
                messages.error(request, msg)
                return redirect('obe:attainment_list')

            log_audit_event(
                action='CALCULATE',
                model_name='CourseAttainmentRun',
                object_id=str(run.pk),
                object_repr=str(run),
                user=request.user,
                details=f"Calculated OBE attainment for {offering.course.code} (v{run.version})"
            )

        messages.success(request, f"Successfully computed OBE attainment v{run.version} for {offering.course.code}.")
        return redirect('obe:attainment_detail', pk=run.pk)


class CourseAttainmentDetailView(LoginRequiredMixin, DetailView):
    """
    Comprehensive display of an attainment calculation run:
    Direct assessment breakdown, Indirect surveys, Final CO scores,
    and the complete PO/PSO Attainment Matrix with CSV export.
    """
    model = CourseAttainmentRun
    template_name = 'obe/attainment_detail.html'
    context_object_name = 'run'

    def get(self, request, *args, **kwargs):
        if request.GET.get('export') == 'csv':
            return self.export_csv()
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        run = self.object
        course = run.course_offering.course
        ctx['course'] = course
        ctx['cos'] = course.course_outcomes.filter(is_active=True).order_by('number')
        ctx['can_review'] = self.request.user.profile.role in [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA]
        return ctx

    def export_csv(self):
        run = self.get_object()
        course = run.course_offering.course
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="attainment_{course.code}_v{run.version}.csv"'
        writer = csv.writer(response)

        writer.writerow(['Course Outcome Attainment Report'])
        writer.writerow(['Course Code', course.code, 'Title', course.title, 'Version', run.version, 'Status', run.get_status_display()])
        writer.writerow([])

        writer.writerow(['CO Code', 'Bloom Level', 'Target %', '% Attained', 'Direct Level (3-pt)', 'Indirect Score', 'Final CO Attainment'])
        for co_code, data in run.direct_attainment_matrix.items():
            ind = run.indirect_attainment_matrix.get(co_code, '-')
            fin = run.overall_co_attainment.get(co_code, '-')
            writer.writerow([
                co_code, data.get('bloom_level'), data.get('target_pct'),
                data.get('percentage_attained'), data.get('level'), ind, fin
            ])

        writer.writerow([])
        writer.writerow(['Program Outcome (PO / PSO) Attainment Matrix'])
        writer.writerow(['Target Outcome', 'Calculated Attainment Score (on 3.0 scale)'])
        for out_code, score in run.po_attainment_matrix.items():
            writer.writerow([out_code, score])

        return response


class ReviewAttainmentRunView(RoleRequiredMixin, View):
    """
    HOD / IQAC review and approval interface for attainment calculation runs.
    """
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA]

    def post(self, request, pk, *args, **kwargs):
        run = get_object_or_404(CourseAttainmentRun, pk=pk)
        new_status = request.POST.get('status')
        comments = request.POST.get('review_comments', '').strip()

        if new_status in [AttainmentRunStatus.REVIEWED, AttainmentRunStatus.APPROVED, AttainmentRunStatus.FROZEN]:
            run.status = new_status
            run.reviewed_by = request.user
            run.review_comments = comments
            if new_status in [AttainmentRunStatus.APPROVED, AttainmentRunStatus.FROZEN]:
                run.approved_by = request.user
                run.approved_at = timezone.now()
            run.save()

            log_audit_event(
                action='APPROVE',
                model_name='CourseAttainmentRun',
                object_id=str(run.pk),
                object_repr=str(run),
                user=request.user,
                details=f"Attainment run v{run.version} for {run.course_offering.course.code} marked {run.get_status_display()}"
            )
            messages.success(request, f"Attainment run status updated to '{run.get_status_display()}'.")
        return redirect('obe:attainment_detail', pk=run.pk)


class NBAEvidenceListView(LoginRequiredMixin, ListView):
    model = NBAEvidenceRecord
    template_name = 'obe/evidence_list.html'
    context_object_name = 'records'

    def get_queryset(self):
        qs = super().get_queryset().select_related('program', 'scheme', 'owner', 'reviewer')
        prog_id = self.request.GET.get('program')
        status = self.request.GET.get('status')
        if prog_id:
            qs = qs.filter(program_id=prog_id)
        if status:
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['programs'] = Program.objects.filter(is_active=True)
        ctx['selected_program'] = self.request.GET.get('program')
        ctx['selected_status'] = self.request.GET.get('status')
        return ctx


class NBAEvidenceCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.FACULTY, Role.IQAC_NBA]
    model = NBAEvidenceRecord
    form_class = NBAEvidenceRecordForm
    template_name = 'obe/evidence_form.html'
    success_url = reverse_lazy('obe:evidence_list')

    def form_valid(self, form):
        form.instance.owner = self.request.user
        response = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='NBAEvidenceRecord',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Logged NBA Evidence: {self.object.title} ({self.object.criterion_number})"
        )
        messages.success(self.request, f"NBA evidence '{self.object.title}' logged.")
        return response


class NBAEvidenceUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.FACULTY, Role.IQAC_NBA]
    model = NBAEvidenceRecord
    form_class = NBAEvidenceRecordForm
    template_name = 'obe/evidence_form.html'
    success_url = reverse_lazy('obe:evidence_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        log_audit_event(
            action='UPDATE',
            model_name='NBAEvidenceRecord',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Updated NBA Evidence: {self.object.title}"
        )
        messages.success(self.request, f"NBA evidence '{self.object.title}' updated.")
        return response


class NBAEvidenceReviewView(RoleRequiredMixin, UpdateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA]
    model = NBAEvidenceRecord
    form_class = NBAEvidenceReviewForm
    template_name = 'obe/evidence_review.html'
    success_url = reverse_lazy('obe:evidence_list')

    def form_valid(self, form):
        form.instance.reviewer = self.request.user
        response = super().form_valid(form)
        log_audit_event(
            action='APPROVE',
            model_name='NBAEvidenceRecord',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Reviewed NBA evidence '{self.object.title}': Status {self.object.get_status_display()}"
        )
        messages.success(self.request, f"Evidence review saved as '{self.object.get_status_display()}'.")
        return response
