"""
Views for Phase 9 Module 3: Training, Internships & Placements.
Implements role-based and record-level access controls, eligibility-validated
drive applications, offer verification, internship mentoring/evaluation,
CSV exports, and NBA Criterion 4 evidence promotion.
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
from apps.institution.models import AcademicRegulationScheme, AcademicYear, Program
from apps.obe.models import NBAEvidenceRecord

from .forms import (
    ApplicationOfferUpdateForm, InternshipEvaluationForm,
    PlacementDriveForm, RecruitingPartnerForm, StudentApplyDriveForm,
    StudentInternshipForm, TrainingProgramForm
)
from .models import (
    ApplicationStatus, DriveStatus, DriveType, InternshipStatus,
    PlacementApplication, PlacementDrive, RecruitingPartner,
    StudentInternship, TrainingProgram
)
from .services.report_engine import (
    compile_placement_summary, export_internships_csv, export_offers_csv
)


STAFF_ROLES = (
    Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD,
    Role.IQAC_NBA, Role.FACULTY, Role.EXAM_CELL, Role.AUDITOR
)
PLACEMENT_STAFF_ROLES = (
    Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA, Role.FACULTY
)
APPROVER_ROLES = (
    Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA
)


class PlacementDashboardView(RoleRequiredMixin, TemplateView):
    allowed_roles = STAFF_ROLES
    template_name = 'placements/dashboard.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        years = AcademicYear.objects.all()
        programs = Program.objects.filter(is_active=True)
        ctx['academic_years'] = years
        ctx['programs'] = programs

        year_id = self.request.GET.get('year', '').strip()
        prog_id = self.request.GET.get('program', '').strip()
        selected_year = years.filter(pk=year_id).first() if year_id else None
        selected_prog = programs.filter(pk=prog_id).first() if prog_id else None

        ctx['selected_year'] = selected_year
        ctx['selected_prog'] = selected_prog
        ctx['summary'] = compile_placement_summary(academic_year=selected_year, program=selected_prog)

        drives = PlacementDrive.objects.select_related('company', 'academic_year')
        internships = StudentInternship.objects.select_related('student__user', 'student__program')
        trainings = TrainingProgram.objects.select_related('academic_year', 'department')
        if selected_year:
            drives = drives.filter(academic_year=selected_year)
            internships = internships.filter(academic_year=selected_year)
            trainings = trainings.filter(academic_year=selected_year)
        if selected_prog:
            internships = internships.filter(student__program=selected_prog)

        ctx['recent_drives'] = drives[:5]
        ctx['recent_internships'] = internships[:5]
        ctx['recent_trainings'] = trainings[:4]
        ctx['can_manage'] = has_role(self.request.user, *PLACEMENT_STAFF_ROLES)
        return ctx


# =========================================================================
# Recruiting Partners
# =========================================================================

class PartnerListView(RoleRequiredMixin, ListView):
    allowed_roles = STAFF_ROLES
    model = RecruitingPartner
    template_name = 'placements/partner_list.html'
    context_object_name = 'partners'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['can_manage'] = has_role(self.request.user, *PLACEMENT_STAFF_ROLES)
        return ctx


class PartnerCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = PLACEMENT_STAFF_ROLES
    model = RecruitingPartner
    form_class = RecruitingPartnerForm
    template_name = 'placements/partner_form.html'
    success_url = reverse_lazy('placements:partner_list')

    def form_valid(self, form):
        resp = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='RecruitingPartner',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            request=self.request,
            details=f"Registered recruiting partner {self.object.name}"
        )
        messages.success(self.request, f"Partner '{self.object.name}' added.")
        return resp


# =========================================================================
# Placement Drives & Eligibility-Enforced Applications
# =========================================================================

class PlacementDriveListView(LoginRequiredMixin, ListView):
    model = PlacementDrive
    template_name = 'placements/drive_list.html'
    context_object_name = 'drives'

    def get_queryset(self):
        qs = super().get_queryset().select_related('company', 'academic_year', 'coordinator')
        dtype = self.request.GET.get('type', '').strip()
        status = self.request.GET.get('status', '').strip()
        if dtype:
            qs = qs.filter(drive_type=dtype)
        if status:
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['drive_types'] = DriveType.choices
        ctx['statuses'] = DriveStatus.choices
        ctx['selected_type'] = self.request.GET.get('type', '')
        ctx['selected_status'] = self.request.GET.get('status', '')
        ctx['can_manage'] = has_role(self.request.user, *PLACEMENT_STAFF_ROLES)
        ctx['is_staff_user'] = has_role(self.request.user, *STAFF_ROLES)
        return ctx


class PlacementDriveCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = PLACEMENT_STAFF_ROLES
    model = PlacementDrive
    form_class = PlacementDriveForm
    template_name = 'placements/drive_form.html'

    def get_initial(self):
        initial = super().get_initial()
        initial['coordinator'] = self.request.user
        return initial

    def form_valid(self, form):
        resp = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='PlacementDrive',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            request=self.request,
            details=f"Created drive {self.object.drive_code} for {self.object.company.name}"
        )
        messages.success(self.request, f"Placement drive '{self.object.drive_code}' announced.")
        return resp

    def get_success_url(self):
        return reverse('placements:drive_detail', kwargs={'pk': self.object.pk})


class PlacementDriveDetailView(LoginRequiredMixin, DetailView):
    model = PlacementDrive
    template_name = 'placements/drive_detail.html'
    context_object_name = 'drive'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        is_staff = has_role(self.request.user, *STAFF_ROLES)
        ctx['is_staff_user'] = is_staff
        ctx['can_manage'] = has_role(self.request.user, *PLACEMENT_STAFF_ROLES)
        ctx['can_verify'] = has_role(self.request.user, *APPROVER_ROLES)

        if is_staff:
            ctx['applications'] = self.object.applications.select_related(
                'student__user', 'student__program', 'verified_by'
            )
        else:
            ctx['applications'] = PlacementApplication.objects.none()

        student_profile = getattr(self.request.user, 'student_profile', None)
        ctx['student_profile'] = student_profile
        ctx['my_application'] = (
            self.object.applications.filter(student=student_profile).first()
            if student_profile else None
        )
        ctx['apply_form'] = StudentApplyDriveForm()
        return ctx


class ApplyDriveView(LoginRequiredMixin, View):
    """
    Allows an authenticated student with a StudentProfile to apply to an OPEN drive,
    strictly validating CGPA cutoff and eligible program rules server-side.
    """
    def post(self, request, pk):
        drive = get_object_or_404(PlacementDrive, pk=pk)
        student_profile = getattr(request.user, 'student_profile', None)
        if not student_profile:
            AuditEvent.log(
                action='PERMISSION_DENIED',
                user=request.user,
                request=request,
                resource_type='PlacementDrive',
                resource_id=str(drive.pk),
                details="Non-student attempted to submit a student placement drive application."
            )
            raise PermissionDenied("Only registered students with an active StudentProfile can apply to drives.")

        if drive.status != DriveStatus.APPLICATIONS_OPEN:
            messages.error(request, f"Applications are closed for drive '{drive.drive_code}'.")
            return redirect('placements:drive_detail', pk=drive.pk)

        if PlacementApplication.objects.filter(drive=drive, student=student_profile).exists():
            messages.info(request, "You have already applied to this placement drive.")
            return redirect('placements:drive_detail', pk=drive.pk)

        form = StudentApplyDriveForm(request.POST)
        if not form.is_valid():
            for errs in form.errors.values():
                for err in errs:
                    messages.error(request, err)
            return redirect('placements:drive_detail', pk=drive.pk)

        app = PlacementApplication(
            drive=drive,
            student=student_profile,
            reported_cgpa=form.cleaned_data['reported_cgpa'],
            remarks=form.cleaned_data['remarks'],
            status=ApplicationStatus.APPLIED
        )
        try:
            app.full_clean()
        except ValidationError as exc:
            for errs in exc.message_dict.values():
                for err in errs:
                    messages.error(request, err)
            return redirect('placements:drive_detail', pk=drive.pk)

        app.save()
        log_audit_event(
            action='CREATE',
            model_name='PlacementApplication',
            object_id=str(app.pk),
            object_repr=str(app),
            user=request.user,
            request=request,
            details=f"Student {student_profile.usn} applied to {drive.drive_code} (CGPA {app.reported_cgpa})"
        )
        messages.success(request, f"Application submitted for {drive.company.name} ({drive.job_role}).")
        return redirect('placements:drive_detail', pk=drive.pk)


class ApplicationUpdateOfferView(RoleRequiredMixin, View):
    allowed_roles = PLACEMENT_STAFF_ROLES

    def post(self, request, pk):
        app = get_object_or_404(PlacementApplication, pk=pk)
        form = ApplicationOfferUpdateForm(request.POST, instance=app)
        if form.is_valid():
            updated = form.save(commit=False)
            try:
                updated.full_clean()
            except ValidationError as exc:
                for errs in exc.message_dict.values():
                    for err in errs:
                        messages.error(request, err)
                return redirect('placements:drive_detail', pk=app.drive_id)

            if updated.status in [ApplicationStatus.OFFERED, ApplicationStatus.ACCEPTED] and has_role(request.user, *APPROVER_ROLES):
                updated.verified_by = request.user
                updated.verified_at = timezone.now()
            updated.save()
            log_audit_event(
                action='UPDATE',
                model_name='PlacementApplication',
                object_id=str(updated.pk),
                object_repr=str(updated),
                user=request.user,
                request=request,
                details=f"Updated application {updated.student.usn} status to {updated.get_status_display()}"
            )
            messages.success(request, f"Updated {updated.student.usn} status to '{updated.get_status_display()}'.")
        else:
            for errs in form.errors.values():
                for err in errs:
                    messages.error(request, err)
        return redirect('placements:drive_detail', pk=app.drive_id)


class OfferExportCSVView(RoleRequiredMixin, View):
    allowed_roles = STAFF_ROLES

    def get(self, request):
        log_audit_event(
            action='EXPORT',
            model_name='PlacementApplication',
            user=request.user,
            request=request,
            details="Exported placement applications & offers CSV"
        )
        return export_offers_csv(PlacementApplication.objects.all())


# =========================================================================
# Student Internships (Record-Level Isolation for Students)
# =========================================================================

class InternshipListView(LoginRequiredMixin, ListView):
    model = StudentInternship
    template_name = 'placements/internship_list.html'
    context_object_name = 'internships'

    def get_queryset(self):
        qs = super().get_queryset().select_related('student__user', 'student__program', 'academic_year', 'faculty_mentor')
        if not has_role(self.request.user, *STAFF_ROLES):
            student_profile = getattr(self.request.user, 'student_profile', None)
            if not student_profile:
                return StudentInternship.objects.none()
            return qs.filter(student=student_profile)

        status = self.request.GET.get('status', '').strip()
        if status:
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['statuses'] = InternshipStatus.choices
        ctx['selected_status'] = self.request.GET.get('status', '')
        ctx['is_staff_user'] = has_role(self.request.user, *STAFF_ROLES)
        ctx['can_manage'] = has_role(self.request.user, *PLACEMENT_STAFF_ROLES)
        return ctx


class InternshipCreateView(LoginRequiredMixin, CreateView):
    model = StudentInternship
    form_class = StudentInternshipForm
    template_name = 'placements/internship_form.html'

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        is_staff = has_role(request.user, *PLACEMENT_STAFF_ROLES)
        has_student_profile = hasattr(request.user, 'student_profile')
        if not (is_staff or has_student_profile):
            raise PermissionDenied("Access denied.")
        return super().dispatch(request, *args, **kwargs)

    def get_initial(self):
        initial = super().get_initial()
        if hasattr(self.request.user, 'student_profile'):
            initial['student'] = self.request.user.student_profile
        return initial

    def form_valid(self, form):
        if not has_role(self.request.user, *PLACEMENT_STAFF_ROLES):
            # Force student owner to prevent forging another student's internship
            form.instance.student = self.request.user.student_profile
            form.instance.status = InternshipStatus.PROPOSED
        resp = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='StudentInternship',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            request=self.request,
            details=f"Logged internship for {self.object.student.usn} at {self.object.organization_name}"
        )
        messages.success(self.request, f"Internship at '{self.object.organization_name}' saved.")
        return resp

    def get_success_url(self):
        return reverse('placements:internship_detail', kwargs={'pk': self.object.pk})


class InternshipDetailView(LoginRequiredMixin, DetailView):
    model = StudentInternship
    template_name = 'placements/internship_detail.html'
    context_object_name = 'internship'

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        self.object = self.get_object()
        is_owner_student = (self.object.student.user_id == request.user.id)
        if not (is_owner_student or has_role(request.user, *STAFF_ROLES)):
            AuditEvent.log(
                action='PERMISSION_DENIED',
                user=request.user,
                request=request,
                resource_type='StudentInternship',
                resource_id=str(self.object.pk),
                details="Unauthorized access attempt to another student's internship record."
            )
            raise PermissionDenied("You cannot view another student's internship record.")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['eval_form'] = InternshipEvaluationForm(instance=self.object)
        ctx['can_evaluate'] = (
            self.object.faculty_mentor_id == self.request.user.id or
            has_role(self.request.user, *APPROVER_ROLES)
        )
        ctx['can_link_evidence'] = has_role(self.request.user, *APPROVER_ROLES)
        ctx['is_staff_user'] = has_role(self.request.user, *STAFF_ROLES)
        return ctx


class InternshipEvaluateView(RoleRequiredMixin, View):
    allowed_roles = PLACEMENT_STAFF_ROLES

    def post(self, request, pk):
        internship = get_object_or_404(StudentInternship, pk=pk)
        if not (internship.faculty_mentor_id == request.user.id or has_role(request.user, *APPROVER_ROLES)):
            AuditEvent.log(
                action='PERMISSION_DENIED',
                user=request.user,
                request=request,
                resource_type='StudentInternship',
                resource_id=str(internship.pk),
                details="Unauthorized internship evaluation attempt."
            )
            raise PermissionDenied("Only the assigned faculty mentor or HOD/Principal/IQAC can evaluate this internship.")

        form = InternshipEvaluationForm(request.POST, instance=internship)
        if form.is_valid():
            form.save()
            log_audit_event(
                action='APPROVE',
                model_name='StudentInternship',
                object_id=str(internship.pk),
                object_repr=str(internship),
                user=request.user,
                request=request,
                details=f"Evaluated internship {internship.student.usn}: {internship.get_status_display()} (Score: {internship.evaluation_score})"
            )
            messages.success(request, f"Internship evaluation saved for {internship.student.usn}.")
        else:
            for errs in form.errors.values():
                for err in errs:
                    messages.error(request, err)
        return redirect('placements:internship_detail', pk=internship.pk)


class InternshipExportCSVView(RoleRequiredMixin, View):
    allowed_roles = STAFF_ROLES

    def get(self, request):
        log_audit_event(
            action='EXPORT',
            model_name='StudentInternship',
            user=request.user,
            request=request,
            details="Exported student internships CSV"
        )
        return export_internships_csv(StudentInternship.objects.all())


# =========================================================================
# Pre-Placement Trainings & NBA Criterion 4 Evidence Bridge
# =========================================================================

class TrainingListView(LoginRequiredMixin, ListView):
    model = TrainingProgram
    template_name = 'placements/training_list.html'
    context_object_name = 'trainings'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['can_manage'] = has_role(self.request.user, *PLACEMENT_STAFF_ROLES)
        return ctx


class TrainingCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = PLACEMENT_STAFF_ROLES
    model = TrainingProgram
    form_class = TrainingProgramForm
    template_name = 'placements/training_form.html'
    success_url = reverse_lazy('placements:training_list')

    def get_initial(self):
        initial = super().get_initial()
        initial['coordinator'] = self.request.user
        return initial

    def form_valid(self, form):
        resp = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='TrainingProgram',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            request=self.request,
            details=f"Created pre-placement training: {self.object.title}"
        )
        messages.success(self.request, f"Training program '{self.object.title}' added.")
        return resp


class CreateNBAEvidenceFromPlacementView(RoleRequiredMixin, View):
    """
    Promotes a verified Placement Drive outcomes summary or an evaluated Student Internship
    directly into apps.obe.NBAEvidenceRecord under NBA Criterion 4 (Students' Performance).
    """
    allowed_roles = APPROVER_ROLES

    def post(self, request, source_type, pk):
        program = Program.objects.filter(is_active=True).first()
        scheme = AcademicRegulationScheme.objects.first()
        if not program or not scheme:
            messages.error(request, "Configure at least one Program and Scheme first.")
            return redirect('placements:dashboard')

        if source_type == 'drive':
            obj = get_object_or_404(PlacementDrive, pk=pk)
            offers = obj.applications.filter(status__in=[ApplicationStatus.OFFERED, ApplicationStatus.ACCEPTED])
            criterion = "Criterion 4: Students' Performance"
            sub_criterion = "4.5 Placement, Higher Studies and Entrepreneurship"
            title = f"Placement Drive {obj.drive_code}: {obj.company.name} ({offers.count()} offers)"
            description = f"{obj.get_drive_type_display()} for {obj.job_role}. CTC: {obj.package_lpa or obj.stipend_inr}. Verified offers: {offers.filter(verified_by__isnull=False).count()}."
            first_prog = obj.eligible_programs.first()
            if first_prog:
                program = first_prog
            redirect_url = reverse('placements:drive_detail', kwargs={'pk': obj.pk})
        elif source_type == 'internship':
            obj = get_object_or_404(StudentInternship, pk=pk)
            criterion = "Criterion 4: Students' Performance"
            sub_criterion = "4.5 Industrial Internship & Professional Readiness"
            title = f"Internship ({obj.student.usn}): {obj.organization_name} [{obj.duration_weeks} weeks]"
            description = f"Domain: {obj.domain}. Score: {obj.evaluation_score or 'N/A'}. Remarks: {obj.evaluation_remarks or 'Completed'}"
            program = obj.student.program
            scheme = obj.student.cohort.regulation_scheme
            redirect_url = reverse('placements:internship_detail', kwargs={'pk': obj.pk})
        else:
            messages.error(request, "Invalid placement evidence source type.")
            return redirect('placements:dashboard')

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
            review_remarks=f"Linked from Placement & Internships module ({source_type} #{obj.pk})."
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
