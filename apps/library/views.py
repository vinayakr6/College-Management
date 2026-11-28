"""
Views for Phase 9 Module 4: Library, Laboratories & Asset Inventory.
Implements atomic library book issue/return circulation, laboratory safety &
utilization tracking, asset maintenance logs, CSV exports, NBA Criterion 6
evidence promotion, and strict role-based authorization.
"""

from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DetailView, ListView, TemplateView, UpdateView, View

from apps.accounts.models import Role, log_audit_event
from apps.accounts.permissions import RoleRequiredMixin, has_role
from apps.institution.models import AcademicRegulationScheme, Department, Program
from apps.obe.models import NBAEvidenceRecord

from .forms import (
    AssetItemForm, AssetMaintenanceForm, IssueBookForm,
    LabUtilizationForm, LaboratoryForm, LibraryResourceForm
)
from .models import (
    AssetCondition, AssetItem, AssetMaintenanceLog, BookCirculation,
    CirculationStatus, LabUtilizationLog, Laboratory, LibraryResource,
    MaintenanceStatus, ResourceCategory
)
from .services.report_engine import (
    compile_library_lab_summary, export_assets_csv,
    export_library_catalogue_csv
)


STAFF_ROLES = (
    Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD,
    Role.IQAC_NBA, Role.FACULTY, Role.EXAM_CELL, Role.AUDITOR
)
ASSET_MANAGE_ROLES = (
    Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA, Role.FACULTY
)
APPROVER_ROLES = (
    Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA
)


class LibraryLabDashboardView(RoleRequiredMixin, TemplateView):
    allowed_roles = STAFF_ROLES
    template_name = 'library/dashboard.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        depts = Department.objects.filter(is_active=True)
        ctx['departments'] = depts
        dept_id = self.request.GET.get('dept', '').strip()
        selected_dept = depts.filter(pk=dept_id).first() if dept_id else None
        ctx['selected_dept'] = selected_dept
        ctx['summary'] = compile_library_lab_summary(department=selected_dept)

        labs = Laboratory.objects.select_related('department', 'in_charge')
        loans = BookCirculation.objects.filter(status=CirculationStatus.ISSUED).select_related('resource', 'borrower')
        maints = AssetMaintenanceLog.objects.select_related('asset__laboratory')
        if selected_dept:
            labs = labs.filter(department=selected_dept)
            loans = loans.filter(resource__department=selected_dept)
            maints = maints.filter(asset__department=selected_dept)

        ctx['labs'] = labs[:6]
        ctx['active_loans'] = loans[:6]
        ctx['recent_maintenances'] = maints[:5]
        ctx['can_manage'] = has_role(self.request.user, *ASSET_MANAGE_ROLES)
        return ctx


# =========================================================================
# Library Catalogue & Circulation
# =========================================================================

class LibraryCatalogueListView(LoginRequiredMixin, ListView):
    model = LibraryResource
    template_name = 'library/catalogue_list.html'
    context_object_name = 'resources'

    def get_queryset(self):
        qs = super().get_queryset().filter(is_active=True).select_related('department')
        q = self.request.GET.get('q', '').strip()
        cat = self.request.GET.get('category', '').strip()
        if q:
            qs = qs.filter(
                Q(title__icontains=q) | Q(authors__icontains=q) | Q(accession_number__icontains=q)
            )
        if cat:
            qs = qs.filter(category=cat)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['categories'] = ResourceCategory.choices
        ctx['selected_category'] = self.request.GET.get('category', '')
        ctx['search_q'] = self.request.GET.get('q', '')
        ctx['is_staff_user'] = has_role(self.request.user, *STAFF_ROLES)
        ctx['can_manage'] = has_role(self.request.user, *ASSET_MANAGE_ROLES)
        return ctx


class LibraryResourceCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = ASSET_MANAGE_ROLES
    model = LibraryResource
    form_class = LibraryResourceForm
    template_name = 'library/resource_form.html'
    success_url = reverse_lazy('library:catalogue_list')

    def form_valid(self, form):
        resp = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='LibraryResource',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            request=self.request,
            details=f"Catalogued library resource {self.object.accession_number}: {self.object.title}"
        )
        messages.success(self.request, f"Resource '{self.object.accession_number}' added to catalogue.")
        return resp


class CatalogueExportCSVView(RoleRequiredMixin, View):
    allowed_roles = STAFF_ROLES

    def get(self, request):
        log_audit_event(
            action='EXPORT',
            model_name='LibraryResource',
            user=request.user,
            request=request,
            details="Exported library catalogue CSV"
        )
        return export_library_catalogue_csv(LibraryResource.objects.all())


class MyLibraryLoansView(LoginRequiredMixin, ListView):
    """Strictly shows only the authenticated user's own borrowed books."""
    model = BookCirculation
    template_name = 'library/my_loans.html'
    context_object_name = 'loans'

    def get_queryset(self):
        return BookCirculation.objects.filter(borrower=self.request.user).select_related('resource', 'issued_by')


class CirculationDeskView(RoleRequiredMixin, ListView):
    allowed_roles = ASSET_MANAGE_ROLES
    model = BookCirculation
    template_name = 'library/circulation_desk.html'
    context_object_name = 'loans'

    def get_queryset(self):
        qs = super().get_queryset().select_related('resource', 'borrower', 'issued_by')
        status = self.request.GET.get('status', '').strip()
        if status:
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['issue_form'] = IssueBookForm()
        ctx['statuses'] = CirculationStatus.choices
        ctx['selected_status'] = self.request.GET.get('status', '')
        return ctx


class IssueBookView(RoleRequiredMixin, View):
    allowed_roles = ASSET_MANAGE_ROLES

    def post(self, request):
        form = IssueBookForm(request.POST)
        if form.is_valid():
            try:
                loan = BookCirculation.issue_book(
                    resource=form.cleaned_data['resource'],
                    borrower=form.cleaned_data['borrower'],
                    due_date=form.cleaned_data['due_date'],
                    issued_by=request.user,
                    remarks=form.cleaned_data['remarks']
                )
                log_audit_event(
                    action='CREATE',
                    model_name='BookCirculation',
                    object_id=str(loan.pk),
                    object_repr=str(loan),
                    user=request.user,
                    request=request,
                    details=f"Issued {loan.resource.accession_number} to {loan.borrower.username}"
                )
                messages.success(request, f"Issued '{loan.resource.title}' to {loan.borrower.username}.")
            except ValidationError as exc:
                messages.error(request, "; ".join(exc.messages))
        else:
            for errs in form.errors.values():
                for err in errs:
                    messages.error(request, err)
        return redirect('library:circulation_desk')


class ReturnBookView(RoleRequiredMixin, View):
    allowed_roles = ASSET_MANAGE_ROLES

    def post(self, request, pk):
        loan = get_object_or_404(BookCirculation, pk=pk)
        fine_raw = request.POST.get('fine_inr', '0') or '0'
        try:
            fine_val = max(Decimal('0.00'), Decimal(fine_raw))
        except Exception:
            fine_val = Decimal('0.00')

        loan.mark_returned(fine_inr=fine_val)
        log_audit_event(
            action='UPDATE',
            model_name='BookCirculation',
            object_id=str(loan.pk),
            object_repr=str(loan),
            user=request.user,
            request=request,
            details=f"Returned {loan.resource.accession_number} from {loan.borrower.username} (Fine INR {fine_val})"
        )
        messages.success(request, f"Marked '{loan.resource.title}' as returned.")
        return redirect('library:circulation_desk')


# =========================================================================
# Laboratories, Assets, Maintenance & Utilization
# =========================================================================

class LaboratoryListView(RoleRequiredMixin, ListView):
    allowed_roles = STAFF_ROLES
    model = Laboratory
    template_name = 'library/lab_list.html'
    context_object_name = 'labs'

    def get_queryset(self):
        return super().get_queryset().select_related('department', 'in_charge', 'linked_evidence')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['can_manage'] = has_role(self.request.user, *ASSET_MANAGE_ROLES)
        return ctx


class LaboratoryCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = ASSET_MANAGE_ROLES
    model = Laboratory
    form_class = LaboratoryForm
    template_name = 'library/lab_form.html'

    def get_initial(self):
        initial = super().get_initial()
        initial['in_charge'] = self.request.user
        return initial

    def form_valid(self, form):
        resp = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='Laboratory',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            request=self.request,
            details=f"Registered laboratory {self.object.lab_code}"
        )
        messages.success(self.request, f"Laboratory '{self.object.lab_code}' registered.")
        return resp

    def get_success_url(self):
        return reverse('library:lab_detail', kwargs={'pk': self.object.pk})


class LaboratoryDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = STAFF_ROLES
    model = Laboratory
    template_name = 'library/lab_detail.html'
    context_object_name = 'lab'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['assets'] = self.object.assets.select_related('custodian')
        ctx['utilizations'] = self.object.utilization_logs.select_related('logged_by')[:10]
        ctx['utilization_form'] = LabUtilizationForm()
        ctx['can_manage'] = has_role(self.request.user, *ASSET_MANAGE_ROLES)
        ctx['can_link_evidence'] = has_role(self.request.user, *APPROVER_ROLES)
        return ctx


class LabUtilizationCreateView(RoleRequiredMixin, View):
    allowed_roles = ASSET_MANAGE_ROLES

    def post(self, request, lab_id):
        lab = get_object_or_404(Laboratory, pk=lab_id)
        form = LabUtilizationForm(request.POST)
        if form.is_valid():
            log = form.save(commit=False)
            log.laboratory = lab
            log.logged_by = request.user
            log.save()
            log_audit_event(
                action='CREATE',
                model_name='LabUtilizationLog',
                object_id=str(log.pk),
                object_repr=str(log),
                user=request.user,
                request=request,
                details=f"Logged {log.hours_used}h utilization in {lab.lab_code}"
            )
            messages.success(request, f"Logged utilization session for {lab.lab_code}.")
        else:
            for errs in form.errors.values():
                for err in errs:
                    messages.error(request, err)
        return redirect('library:lab_detail', pk=lab.pk)


class AssetListView(RoleRequiredMixin, ListView):
    allowed_roles = STAFF_ROLES
    model = AssetItem
    template_name = 'library/asset_list.html'
    context_object_name = 'assets'

    def get_queryset(self):
        qs = super().get_queryset().select_related('department', 'laboratory', 'custodian')
        cond = self.request.GET.get('condition', '').strip()
        dept = self.request.GET.get('dept', '').strip()
        if cond:
            qs = qs.filter(condition=cond)
        if dept:
            qs = qs.filter(department_id=dept)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['conditions'] = AssetCondition.choices
        ctx['departments'] = Department.objects.filter(is_active=True)
        ctx['selected_condition'] = self.request.GET.get('condition', '')
        ctx['selected_dept'] = self.request.GET.get('dept', '')
        ctx['can_manage'] = has_role(self.request.user, *ASSET_MANAGE_ROLES)
        return ctx


class AssetCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = ASSET_MANAGE_ROLES
    model = AssetItem
    form_class = AssetItemForm
    template_name = 'library/asset_form.html'
    success_url = reverse_lazy('library:asset_list')

    def get_initial(self):
        initial = super().get_initial()
        initial['custodian'] = self.request.user
        return initial

    def form_valid(self, form):
        resp = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='AssetItem',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            request=self.request,
            details=f"Registered asset {self.object.asset_tag} ({self.object.name})"
        )
        messages.success(self.request, f"Asset '{self.object.asset_tag}' added to inventory.")
        return resp


class AssetExportCSVView(RoleRequiredMixin, View):
    allowed_roles = STAFF_ROLES

    def get(self, request):
        log_audit_event(
            action='EXPORT',
            model_name='AssetItem',
            user=request.user,
            request=request,
            details="Exported lab & equipment asset inventory CSV"
        )
        return export_assets_csv(AssetItem.objects.all())


class MaintenanceListView(RoleRequiredMixin, ListView):
    allowed_roles = STAFF_ROLES
    model = AssetMaintenanceLog
    template_name = 'library/maintenance_list.html'
    context_object_name = 'logs'

    def get_queryset(self):
        return super().get_queryset().select_related('asset__laboratory', 'logged_by')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['can_manage'] = has_role(self.request.user, *ASSET_MANAGE_ROLES)
        return ctx


class MaintenanceCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = ASSET_MANAGE_ROLES
    model = AssetMaintenanceLog
    form_class = AssetMaintenanceForm
    template_name = 'library/maintenance_form.html'
    success_url = reverse_lazy('library:maintenance_list')

    def form_valid(self, form):
        form.instance.logged_by = self.request.user
        resp = super().form_valid(form)
        # Reflect asset condition automatically when maintenance opens/closes
        asset = self.object.asset
        if self.object.status in [MaintenanceStatus.SCHEDULED, MaintenanceStatus.IN_PROGRESS]:
            asset.condition = AssetCondition.UNDER_MAINTENANCE
            asset.save(update_fields=['condition'])
        elif self.object.status == MaintenanceStatus.COMPLETED:
            asset.condition = AssetCondition.OPERATIONAL
            asset.save(update_fields=['condition'])

        log_audit_event(
            action='CREATE',
            model_name='AssetMaintenanceLog',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            request=self.request,
            details=f"Logged {self.object.get_maintenance_type_display()} on {asset.asset_tag}"
        )
        messages.success(self.request, f"Maintenance log created for '{asset.asset_tag}'.")
        return resp


class CreateNBAEvidenceFromLabView(RoleRequiredMixin, View):
    """
    Promotes a compliant Laboratory & Equipment dossier directly into
    apps.obe.NBAEvidenceRecord under NBA Criterion 6 (Facilities and Technical Support).
    """
    allowed_roles = APPROVER_ROLES

    def post(self, request, pk):
        lab = get_object_or_404(Laboratory, pk=pk)
        if lab.linked_evidence:
            messages.info(request, f"Already linked to NBA Evidence #{lab.linked_evidence_id}.")
            return redirect('library:lab_detail', pk=lab.pk)

        program = lab.department.programs.filter(is_active=True).first() or Program.objects.filter(is_active=True).first()
        scheme = AcademicRegulationScheme.objects.first()
        if not program or not scheme:
            messages.error(request, "Configure a Program and Scheme first.")
            return redirect('library:lab_detail', pk=lab.pk)

        assets_cnt = lab.assets.count()
        total_val = sum((a.purchase_cost_inr * a.quantity) for a in lab.assets.all())
        evidence = NBAEvidenceRecord.objects.create(
            criterion_number="Criterion 6: Facilities and Technical Support",
            sub_criterion="6.1 Adequate and Well-Equipped Laboratories & Safety",
            program=program,
            scheme=scheme,
            title=f"Lab Dossier {lab.lab_code}: {lab.name} ({assets_cnt} Equipment Items)",
            description=(
                f"Room: {lab.room_number}, Capacity: {lab.seating_capacity}. "
                f"Safety status: {lab.get_safety_compliance_status_display()}. "
                f"Equipment valuation: INR {total_val}."
            ),
            owner=request.user,
            reviewer=request.user,
            status='APPROVED',
            review_remarks=f"Linked from Laboratory Inventory #{lab.pk}."
        )
        lab.linked_evidence = evidence
        lab.save(update_fields=['linked_evidence'])

        log_audit_event(
            action='CREATE',
            model_name='NBAEvidenceRecord',
            object_id=str(evidence.pk),
            object_repr=str(evidence),
            user=request.user,
            request=request,
            details=f"Promoted Laboratory {lab.lab_code} to NBA Criterion 6 Evidence #{evidence.pk}"
        )
        messages.success(request, f"Linked to NBA Evidence Vault: '{evidence.title}'.")
        return redirect('library:lab_detail', pk=lab.pk)
