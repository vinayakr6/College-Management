"""
Views for Phase 9 Module 2: Research, Innovation, Patents & Student Projects.
Enforces server-side role and record-level authorization, 11-PO/12-PO scheme
integrity on student projects, NBA evidence linkage, and CSV reporting.
"""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, DetailView, ListView, TemplateView, UpdateView, View

from apps.accounts.models import AuditEvent, Role, log_audit_event
from apps.accounts.permissions import RoleRequiredMixin, has_role
from apps.institution.models import (
    AcademicRegulationScheme, AcademicYear, Department,
    OutcomeFrameworkType, Program
)
from apps.obe.models import NBAEvidenceRecord

from .forms import (
    PatentRecordForm, ResearchGrantConsultancyForm, ResearchPublicationForm,
    StudentProjectEvaluationForm, StudentProjectForm, StudentProjectMemberForm
)
from .models import (
    EngagementType, GrantStatus, PatentRecord, PatentStatus, ProjectCategory,
    ProjectStatus, PublicationStatus, PublicationType,
    ResearchGrantConsultancy, ResearchPublication, StudentProject,
    StudentProjectMember
)
from .services.report_engine import (
    compile_research_summary, export_grants_csv,
    export_projects_csv, export_publications_csv
)


STAFF_ROLES = (
    Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD,
    Role.IQAC_NBA, Role.FACULTY, Role.EXAM_CELL, Role.AUDITOR
)
VERIFIER_ROLES = (
    Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA
)
FACULTY_WRITE_ROLES = (
    Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA, Role.FACULTY
)


class ResearchDashboardView(RoleRequiredMixin, TemplateView):
    allowed_roles = STAFF_ROLES
    template_name = 'research/dashboard.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        years = AcademicYear.objects.all()
        depts = Department.objects.filter(is_active=True)
        ctx['academic_years'] = years
        ctx['departments'] = depts

        year_id = self.request.GET.get('year', '').strip()
        dept_id = self.request.GET.get('dept', '').strip()
        selected_year = years.filter(pk=year_id).first() if year_id else None
        selected_dept = depts.filter(pk=dept_id).first() if dept_id else None

        ctx['selected_year'] = selected_year
        ctx['selected_dept'] = selected_dept
        ctx['summary'] = compile_research_summary(academic_year=selected_year, department=selected_dept)

        pubs = ResearchPublication.objects.select_related('department', 'lead_author', 'academic_year')
        grants = ResearchGrantConsultancy.objects.select_related('department', 'principal_investigator')
        patents = PatentRecord.objects.select_related('department', 'lead_inventor')
        projects = StudentProject.objects.select_related('program', 'scheme', 'guide')

        if selected_year:
            pubs = pubs.filter(academic_year=selected_year)
            grants = grants.filter(academic_year=selected_year)
            patents = patents.filter(academic_year=selected_year)
            projects = projects.filter(academic_year=selected_year)
        if selected_dept:
            pubs = pubs.filter(department=selected_dept)
            grants = grants.filter(department=selected_dept)
            patents = patents.filter(department=selected_dept)
            projects = projects.filter(program__department=selected_dept)

        ctx['recent_publications'] = pubs[:5]
        ctx['recent_grants'] = grants[:5]
        ctx['recent_patents'] = patents[:5]
        ctx['recent_projects'] = projects[:5]
        ctx['can_create'] = has_role(self.request.user, *FACULTY_WRITE_ROLES)
        ctx['can_verify'] = has_role(self.request.user, *VERIFIER_ROLES)
        return ctx


# =========================================================================
# Publications
# =========================================================================

class PublicationListView(RoleRequiredMixin, ListView):
    allowed_roles = STAFF_ROLES
    model = ResearchPublication
    template_name = 'research/publication_list.html'
    context_object_name = 'publications'

    def get_queryset(self):
        qs = super().get_queryset().select_related('academic_year', 'department', 'lead_author', 'linked_evidence')
        ptype = self.request.GET.get('type', '').strip()
        dept = self.request.GET.get('dept', '').strip()
        status = self.request.GET.get('status', '').strip()
        if ptype:
            qs = qs.filter(publication_type=ptype)
        if dept:
            qs = qs.filter(department_id=dept)
        if status:
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['pub_types'] = PublicationType.choices
        ctx['statuses'] = PublicationStatus.choices
        ctx['departments'] = Department.objects.filter(is_active=True)
        ctx['selected_type'] = self.request.GET.get('type', '')
        ctx['selected_dept'] = self.request.GET.get('dept', '')
        ctx['selected_status'] = self.request.GET.get('status', '')
        ctx['can_create'] = has_role(self.request.user, *FACULTY_WRITE_ROLES)
        ctx['can_verify'] = has_role(self.request.user, *VERIFIER_ROLES)
        return ctx


class PublicationCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = FACULTY_WRITE_ROLES
    model = ResearchPublication
    form_class = ResearchPublicationForm
    template_name = 'research/publication_form.html'
    success_url = reverse_lazy('research:publication_list')

    def form_valid(self, form):
        form.instance.lead_author = self.request.user
        if form.instance.status == PublicationStatus.VERIFIED and not has_role(self.request.user, *VERIFIER_ROLES):
            form.instance.status = PublicationStatus.PUBLISHED
        resp = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='ResearchPublication',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            request=self.request,
            details=f"Logged publication: {self.object.title[:80]}"
        )
        messages.success(self.request, f"Publication '{self.object.title}' saved.")
        return resp


class PublicationUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = FACULTY_WRITE_ROLES
    model = ResearchPublication
    form_class = ResearchPublicationForm
    template_name = 'research/publication_form.html'
    success_url = reverse_lazy('research:publication_list')

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        self.object = self.get_object()
        if not (self.object.lead_author_id == request.user.id or has_role(request.user, *VERIFIER_ROLES)):
            AuditEvent.log(
                action='PERMISSION_DENIED',
                user=request.user,
                request=request,
                resource_type='ResearchPublication',
                resource_id=str(self.object.pk),
                details="Unauthorized edit attempt on another faculty's publication."
            )
            raise PermissionDenied("Only the lead author or HOD/IQAC verifier can edit this publication.")
        if self.object.status == PublicationStatus.VERIFIED and not has_role(request.user, Role.SUPER_ADMIN, Role.PRINCIPAL):
            messages.error(request, "Verified NBA Criterion 5 publications cannot be altered.")
            return redirect('research:publication_list')
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        resp = super().form_valid(form)
        log_audit_event(
            action='UPDATE',
            model_name='ResearchPublication',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            request=self.request,
            details=f"Updated publication #{self.object.pk}"
        )
        messages.success(self.request, "Publication updated.")
        return resp


class PublicationVerifyView(RoleRequiredMixin, View):
    allowed_roles = VERIFIER_ROLES

    def post(self, request, pk):
        pub = get_object_or_404(ResearchPublication, pk=pk)
        pub.status = PublicationStatus.VERIFIED
        pub.verified_by = request.user
        pub.verified_at = timezone.now()
        try:
            pub.full_clean()
        except ValidationError as exc:
            for errs in exc.message_dict.values():
                for err in errs:
                    messages.error(request, err)
            return redirect('research:publication_list')

        pub.save()
        log_audit_event(
            action='APPROVE',
            model_name='ResearchPublication',
            object_id=str(pub.pk),
            object_repr=str(pub),
            user=request.user,
            request=request,
            details=f"Verified publication for NBA Criterion 5: {pub.title[:80]}"
        )
        messages.success(request, f"Publication '{pub.title}' verified for NBA Criterion 5.")
        return redirect('research:publication_list')


class PublicationExportCSVView(RoleRequiredMixin, View):
    allowed_roles = STAFF_ROLES

    def get(self, request):
        log_audit_event(
            action='EXPORT',
            model_name='ResearchPublication',
            user=request.user,
            request=request,
            details="Exported research publications CSV"
        )
        return export_publications_csv(ResearchPublication.objects.all())


# =========================================================================
# Grants & Consultancy
# =========================================================================

class GrantListView(RoleRequiredMixin, ListView):
    allowed_roles = STAFF_ROLES
    model = ResearchGrantConsultancy
    template_name = 'research/grant_list.html'
    context_object_name = 'grants'

    def get_queryset(self):
        qs = super().get_queryset().select_related('academic_year', 'department', 'principal_investigator', 'linked_evidence')
        etype = self.request.GET.get('type', '').strip()
        dept = self.request.GET.get('dept', '').strip()
        if etype:
            qs = qs.filter(engagement_type=etype)
        if dept:
            qs = qs.filter(department_id=dept)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['engagement_types'] = EngagementType.choices
        ctx['departments'] = Department.objects.filter(is_active=True)
        ctx['selected_type'] = self.request.GET.get('type', '')
        ctx['selected_dept'] = self.request.GET.get('dept', '')
        ctx['can_create'] = has_role(self.request.user, *FACULTY_WRITE_ROLES)
        ctx['can_verify'] = has_role(self.request.user, *VERIFIER_ROLES)
        return ctx


class GrantCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = FACULTY_WRITE_ROLES
    model = ResearchGrantConsultancy
    form_class = ResearchGrantConsultancyForm
    template_name = 'research/grant_form.html'
    success_url = reverse_lazy('research:grant_list')

    def get_initial(self):
        initial = super().get_initial()
        initial['principal_investigator'] = self.request.user
        return initial

    def form_valid(self, form):
        resp = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='ResearchGrantConsultancy',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            request=self.request,
            details=f"Logged grant/consultancy {self.object.project_code} (INR {self.object.sanctioned_amount_inr})"
        )
        messages.success(self.request, f"Grant/Consultancy '{self.object.project_code}' recorded.")
        return resp


class GrantUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = FACULTY_WRITE_ROLES
    model = ResearchGrantConsultancy
    form_class = ResearchGrantConsultancyForm
    template_name = 'research/grant_form.html'
    success_url = reverse_lazy('research:grant_list')

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        self.object = self.get_object()
        if not (self.object.principal_investigator_id == request.user.id or has_role(request.user, *VERIFIER_ROLES)):
            AuditEvent.log(
                action='PERMISSION_DENIED',
                user=request.user,
                request=request,
                resource_type='ResearchGrantConsultancy',
                resource_id=str(self.object.pk),
                details="Unauthorized edit attempt on another investigator's grant."
            )
            raise PermissionDenied("Only the Principal Investigator or HOD/IQAC/Principal can edit this grant.")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        resp = super().form_valid(form)
        log_audit_event(
            action='UPDATE',
            model_name='ResearchGrantConsultancy',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            request=self.request,
            details=f"Updated grant {self.object.project_code}"
        )
        messages.success(self.request, f"Grant '{self.object.project_code}' updated.")
        return resp


class GrantExportCSVView(RoleRequiredMixin, View):
    allowed_roles = STAFF_ROLES

    def get(self, request):
        log_audit_event(
            action='EXPORT',
            model_name='ResearchGrantConsultancy',
            user=request.user,
            request=request,
            details="Exported research grants & consultancy CSV"
        )
        return export_grants_csv(ResearchGrantConsultancy.objects.all())


# =========================================================================
# Patents & IP Records
# =========================================================================

class PatentListView(RoleRequiredMixin, ListView):
    allowed_roles = STAFF_ROLES
    model = PatentRecord
    template_name = 'research/patent_list.html'
    context_object_name = 'patents'

    def get_queryset(self):
        qs = super().get_queryset().select_related('academic_year', 'department', 'lead_inventor', 'linked_evidence')
        status = self.request.GET.get('status', '').strip()
        if status:
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['statuses'] = PatentStatus.choices
        ctx['selected_status'] = self.request.GET.get('status', '')
        ctx['can_create'] = has_role(self.request.user, *FACULTY_WRITE_ROLES)
        ctx['can_verify'] = has_role(self.request.user, *VERIFIER_ROLES)
        return ctx


class PatentCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = FACULTY_WRITE_ROLES
    model = PatentRecord
    form_class = PatentRecordForm
    template_name = 'research/patent_form.html'
    success_url = reverse_lazy('research:patent_list')

    def get_initial(self):
        initial = super().get_initial()
        initial['lead_inventor'] = self.request.user
        return initial

    def form_valid(self, form):
        resp = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='PatentRecord',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            request=self.request,
            details=f"Logged patent application {self.object.application_number}"
        )
        messages.success(self.request, f"Patent '{self.object.application_number}' recorded.")
        return resp


class PatentUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = FACULTY_WRITE_ROLES
    model = PatentRecord
    form_class = PatentRecordForm
    template_name = 'research/patent_form.html'
    success_url = reverse_lazy('research:patent_list')

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        self.object = self.get_object()
        if not (self.object.lead_inventor_id == request.user.id or has_role(request.user, *VERIFIER_ROLES)):
            AuditEvent.log(
                action='PERMISSION_DENIED',
                user=request.user,
                request=request,
                resource_type='PatentRecord',
                resource_id=str(self.object.pk),
                details="Unauthorized edit attempt on patent record."
            )
            raise PermissionDenied("Only the lead inventor or HOD/IQAC/Principal can edit this patent.")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        resp = super().form_valid(form)
        log_audit_event(
            action='UPDATE',
            model_name='PatentRecord',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            request=self.request,
            details=f"Updated patent {self.object.application_number}"
        )
        messages.success(self.request, f"Patent '{self.object.application_number}' updated.")
        return resp


# =========================================================================
# Student Projects (Scheme-Aware 11-PO / 12-PO)
# =========================================================================

class StudentProjectListView(LoginRequiredMixin, ListView):
    model = StudentProject
    template_name = 'research/project_list.html'
    context_object_name = 'projects'

    def get_queryset(self):
        qs = super().get_queryset().select_related('academic_year', 'program', 'scheme', 'guide')
        cat = self.request.GET.get('category', '').strip()
        fw = self.request.GET.get('framework', '').strip()
        prog = self.request.GET.get('program', '').strip()
        if cat:
            qs = qs.filter(category=cat)
        if fw:
            qs = qs.filter(scheme__outcome_framework=fw)
        if prog:
            qs = qs.filter(program_id=prog)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['categories'] = ProjectCategory.choices
        ctx['frameworks'] = OutcomeFrameworkType.choices
        ctx['programs'] = Program.objects.filter(is_active=True)
        ctx['selected_category'] = self.request.GET.get('category', '')
        ctx['selected_framework'] = self.request.GET.get('framework', '')
        ctx['selected_program'] = self.request.GET.get('program', '')
        ctx['can_create'] = has_role(self.request.user, *FACULTY_WRITE_ROLES)
        ctx['is_staff_user'] = has_role(self.request.user, *STAFF_ROLES)
        return ctx


class StudentProjectCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = FACULTY_WRITE_ROLES
    model = StudentProject
    form_class = StudentProjectForm
    template_name = 'research/project_form.html'

    def get_initial(self):
        initial = super().get_initial()
        initial['guide'] = self.request.user
        return initial

    def form_valid(self, form):
        resp = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='StudentProject',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            request=self.request,
            details=f"Registered student project {self.object.project_code} ({self.object.scheme.get_outcome_framework_display()})"
        )
        messages.success(self.request, f"Student project '{self.object.project_code}' created.")
        return resp

    def get_success_url(self):
        return reverse('research:project_detail', kwargs={'pk': self.object.pk})


class StudentProjectUpdateView(LoginRequiredMixin, UpdateView):
    model = StudentProject
    form_class = StudentProjectForm
    template_name = 'research/project_form.html'

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        self.object = self.get_object()
        is_team_student = (
            hasattr(request.user, 'student_profile') and
            self.object.team_members.filter(student=request.user.student_profile).exists()
        )
        can_edit = (
            self.object.guide_id == request.user.id or
            has_role(request.user, *VERIFIER_ROLES) or
            (is_team_student and self.object.status in [ProjectStatus.PROPOSED, ProjectStatus.IN_PROGRESS])
        )
        if not can_edit:
            AuditEvent.log(
                action='PERMISSION_DENIED',
                user=request.user,
                request=request,
                resource_type='StudentProject',
                resource_id=str(self.object.pk),
                details="Unauthorized edit attempt on student project."
            )
            raise PermissionDenied("Only the project guide, HOD/IQAC verifier, or an active team member (pre-evaluation) can edit.")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        resp = super().form_valid(form)
        log_audit_event(
            action='UPDATE',
            model_name='StudentProject',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            request=self.request,
            details=f"Updated student project {self.object.project_code}"
        )
        messages.success(self.request, f"Student project '{self.object.project_code}' updated.")
        return resp

    def get_success_url(self):
        return reverse('research:project_detail', kwargs={'pk': self.object.pk})


class StudentProjectDetailView(LoginRequiredMixin, DetailView):
    model = StudentProject
    template_name = 'research/project_detail.html'
    context_object_name = 'project'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['team_members'] = self.object.team_members.select_related('student__user', 'student__cohort')
        ctx['member_form'] = StudentProjectMemberForm()
        ctx['eval_form'] = StudentProjectEvaluationForm(instance=self.object)
        ctx['can_manage_team'] = (
            self.object.guide_id == self.request.user.id or
            has_role(self.request.user, *VERIFIER_ROLES)
        )
        ctx['can_evaluate'] = (
            self.object.guide_id == self.request.user.id or
            has_role(self.request.user, *VERIFIER_ROLES)
        )
        ctx['can_link_evidence'] = has_role(self.request.user, *VERIFIER_ROLES)
        return ctx


class StudentProjectMemberAddView(RoleRequiredMixin, View):
    allowed_roles = FACULTY_WRITE_ROLES

    def post(self, request, project_id):
        project = get_object_or_404(StudentProject, pk=project_id)
        if not (project.guide_id == request.user.id or has_role(request.user, *VERIFIER_ROLES)):
            raise PermissionDenied("Only the guide or HOD/IQAC can modify team membership.")
        form = StudentProjectMemberForm(request.POST)
        if form.is_valid():
            member = form.save(commit=False)
            member.project = project
            member.save()
            log_audit_event(
                action='CREATE',
                model_name='StudentProjectMember',
                object_id=str(member.pk),
                object_repr=str(member),
                user=request.user,
                request=request,
                details=f"Assigned student {member.student.usn} to project {project.project_code}"
            )
            messages.success(request, f"Added student {member.student.usn} to {project.project_code}.")
        else:
            messages.error(request, "Could not add student member (check for duplicates).")
        return redirect('research:project_detail', pk=project.pk)


class StudentProjectEvaluateView(RoleRequiredMixin, View):
    allowed_roles = FACULTY_WRITE_ROLES

    def post(self, request, pk):
        project = get_object_or_404(StudentProject, pk=pk)
        if not (project.guide_id == request.user.id or has_role(request.user, *VERIFIER_ROLES)):
            AuditEvent.log(
                action='PERMISSION_DENIED',
                user=request.user,
                request=request,
                resource_type='StudentProject',
                resource_id=str(project.pk),
                details="Unauthorized evaluation attempt on student project."
            )
            raise PermissionDenied("Only the project guide or HOD/IQAC verifier can evaluate this project.")

        form = StudentProjectEvaluationForm(request.POST, instance=project)
        if form.is_valid():
            updated = form.save(commit=False)
            if updated.status in [ProjectStatus.EVALUATED, ProjectStatus.COMPLETED]:
                updated.approved_by = request.user
            updated.save()
            log_audit_event(
                action='APPROVE',
                model_name='StudentProject',
                object_id=str(updated.pk),
                object_repr=str(updated),
                user=request.user,
                request=request,
                details=f"Evaluated project {updated.project_code}: {updated.get_status_display()} (Score: {updated.evaluation_score})"
            )
            messages.success(request, f"Evaluation saved for '{updated.project_code}'.")
        else:
            for errs in form.errors.values():
                for err in errs:
                    messages.error(request, err)
        return redirect('research:project_detail', pk=project.pk)


class StudentProjectExportCSVView(RoleRequiredMixin, View):
    allowed_roles = STAFF_ROLES

    def get(self, request):
        log_audit_event(
            action='EXPORT',
            model_name='StudentProject',
            user=request.user,
            request=request,
            details="Exported student projects CSV"
        )
        return export_projects_csv(StudentProject.objects.all())


# =========================================================================
# NBA Evidence Vault Bridge
# =========================================================================

class CreateNBAEvidenceFromResearchView(RoleRequiredMixin, View):
    """
    Promotes a verified publication, grant, patent, or evaluated student project
    directly into apps.obe.NBAEvidenceRecord for NBA Criterion 3 / Criterion 5 readiness.
    """
    allowed_roles = VERIFIER_ROLES

    def post(self, request, source_type, pk):
        scheme = AcademicRegulationScheme.objects.first()
        program = Program.objects.filter(is_active=True).first()
        if not scheme or not program:
            messages.error(request, "Configure at least one Program and Scheme before linking NBA evidence.")
            return redirect('research:dashboard')

        if source_type == 'publication':
            obj = get_object_or_404(ResearchPublication, pk=pk)
            criterion = "Criterion 5: Faculty Information and Contributions"
            sub_criterion = "5.8 Research & Publications"
            title = f"Publication: {obj.title}"
            description = f"{obj.get_publication_type_display()} in {obj.journal_or_conference_name}. DOI/ISSN: {obj.doi_or_url or obj.issn_isbn}"
            dept_prog = obj.department.programs.first()
            if dept_prog:
                program = dept_prog
            redirect_url = reverse('research:publication_list')
        elif source_type == 'grant':
            obj = get_object_or_404(ResearchGrantConsultancy, pk=pk)
            criterion = "Criterion 5: Faculty Information and Contributions"
            sub_criterion = "5.8.2 Sponsored Research & Consultancy"
            title = f"{obj.project_code}: {obj.title} (INR {obj.sanctioned_amount_inr})"
            description = f"Funded by {obj.funding_agency}. Deliverables: {obj.deliverables_summary or 'Active execution'}"
            dept_prog = obj.department.programs.first()
            if dept_prog:
                program = dept_prog
            redirect_url = reverse('research:grant_list')
        elif source_type == 'patent':
            obj = get_object_or_404(PatentRecord, pk=pk)
            criterion = "Criterion 5: Faculty Information and Contributions"
            sub_criterion = "5.8.3 Patents & IP Filings"
            title = f"Patent {obj.application_number}: {obj.title}"
            description = f"Status: {obj.get_status_display()} ({obj.patent_office}). Inventors: {obj.inventors_list}"
            dept_prog = obj.department.programs.first()
            if dept_prog:
                program = dept_prog
            redirect_url = reverse('research:patent_list')
        elif source_type == 'project':
            obj = get_object_or_404(StudentProject, pk=pk)
            criterion = "Criterion 3: Course Outcomes and Program Outcomes"
            sub_criterion = "3.3 Capstone Project PO Attainment Evidence"
            title = f"Capstone Project {obj.project_code}: {obj.title}"
            description = f"Scheme: {obj.scheme.name}. POs: {obj.target_po_codes or 'N/A'}. Score: {obj.evaluation_score}"
            program = obj.program
            scheme = obj.scheme
            redirect_url = reverse('research:project_detail', kwargs={'pk': obj.pk})
        else:
            messages.error(request, "Invalid research evidence source type.")
            return redirect('research:dashboard')

        if obj.linked_evidence:
            messages.info(request, f"Already linked to NBA Evidence #{obj.linked_evidence_id}.")
            return redirect(redirect_url)

        evidence = NBAEvidenceRecord.objects.create(
            criterion_number=criterion[:100],
            sub_criterion=sub_criterion[:100],
            program=program,
            scheme=scheme,
            title=title[:255],
            description=description,
            owner=request.user,
            reviewer=request.user,
            status='APPROVED',
            review_remarks=f"Linked from verified Research module ({source_type} #{obj.pk})."
        )
        obj.linked_evidence = evidence
        obj.save()

        log_audit_event(
            action='CREATE',
            model_name='NBAEvidenceRecord',
            object_id=str(evidence.pk),
            object_repr=str(evidence),
            user=request.user,
            request=request,
            details=f"Promoted {source_type} #{obj.pk} to NBA Evidence #{evidence.pk}"
        )
        messages.success(request, f"Linked to NBA Evidence Vault: '{evidence.title}'.")
        return redirect(redirect_url)
