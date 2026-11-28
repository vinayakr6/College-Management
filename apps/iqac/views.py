"""
Views for Phase 9 Module 1: IQAC, Institutional Committees, Meetings,
Academic Events/FDPs, Quality Initiatives, and IQAC Annual Reports.
Enforces server-side role & record-level authorization and full audit logging.
"""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Avg, Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, DetailView, ListView, TemplateView, UpdateView, View

from apps.accounts.models import AuditEvent, Role, log_audit_event
from apps.accounts.permissions import RoleRequiredMixin, has_role
from apps.institution.models import AcademicRegulationScheme, AcademicYear, Department, Program
from apps.obe.models import NBAEvidenceRecord

from .forms import (
    AcademicEventForm, ActionItemStatusForm, CommitteeForm,
    CommitteeMeetingForm, CommitteeMemberForm, EventParticipationForm,
    IQACAnnualReportGenerateForm, MeetingActionItemForm, QualityInitiativeForm
)
from .models import (
    AcademicEvent, ActionItemStatus, AnnualReportStatus, Committee,
    CommitteeMeeting, CommitteeMember, CommitteeType, EventCategory,
    EventParticipation, EventStatus, IQACAnnualReport, InitiativeCategory,
    InitiativeStatus, MeetingActionItem, MeetingStatus, QualityInitiative
)
from .services.report_engine import (
    compile_annual_report_summary, export_annual_report_csv,
    export_event_participation_csv
)


STAFF_ROLES = (
    Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD,
    Role.IQAC_NBA, Role.FACULTY, Role.EXAM_CELL, Role.AUDITOR
)
GOVERNANCE_ADMIN_ROLES = (
    Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA
)
EVENT_STAFF_ROLES = (
    Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA, Role.FACULTY
)


class IQACDashboardView(RoleRequiredMixin, TemplateView):
    allowed_roles = STAFF_ROLES
    template_name = 'iqac/dashboard.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        years = AcademicYear.objects.all()
        ctx['academic_years'] = years

        year_id = self.request.GET.get('year')
        selected_year = years.filter(pk=year_id).first() if year_id else years.filter(is_current=True).first()
        if not selected_year:
            selected_year = years.first()
        ctx['selected_year'] = selected_year

        if selected_year:
            ctx['summary'] = compile_annual_report_summary(selected_year)
            ctx['recent_meetings'] = CommitteeMeeting.objects.filter(
                committee__academic_year=selected_year
            ).select_related('committee').order_by('-meeting_date')[:5]
            ctx['open_action_items'] = MeetingActionItem.objects.filter(
                meeting__committee__academic_year=selected_year,
                status__in=[ActionItemStatus.OPEN, ActionItemStatus.IN_PROGRESS]
            ).select_related('meeting', 'assigned_to').order_by('target_date')[:6]
            ctx['recent_events'] = AcademicEvent.objects.filter(
                academic_year=selected_year
            ).select_related('organizing_department', 'coordinator').order_by('-start_date')[:5]
            ctx['recent_initiatives'] = QualityInitiative.objects.filter(
                academic_year=selected_year
            ).select_related('department', 'lead_owner')[:5]
            ctx['recent_reports'] = IQACAnnualReport.objects.filter(
                academic_year=selected_year
            ).order_by('-version')[:3]
        else:
            ctx['summary'] = None
            ctx['recent_meetings'] = []
            ctx['open_action_items'] = []
            ctx['recent_events'] = []
            ctx['recent_initiatives'] = []
            ctx['recent_reports'] = []

        ctx['can_manage_governance'] = has_role(self.request.user, *GOVERNANCE_ADMIN_ROLES)
        ctx['can_manage_events'] = has_role(self.request.user, *EVENT_STAFF_ROLES)
        return ctx


# =========================================================================
# Committees & Membership
# =========================================================================

class CommitteeListView(RoleRequiredMixin, ListView):
    allowed_roles = STAFF_ROLES
    model = Committee
    template_name = 'iqac/committee_list.html'
    context_object_name = 'committees'

    def get_queryset(self):
        qs = super().get_queryset().select_related(
            'department', 'academic_year', 'chairperson', 'convener'
        )
        ctype = self.request.GET.get('type', '').strip()
        dept_id = self.request.GET.get('dept', '').strip()
        if ctype:
            qs = qs.filter(committee_type=ctype)
        if dept_id:
            qs = qs.filter(department_id=dept_id)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['committee_types'] = CommitteeType.choices
        ctx['departments'] = Department.objects.filter(is_active=True)
        ctx['selected_type'] = self.request.GET.get('type', '')
        ctx['selected_dept'] = self.request.GET.get('dept', '')
        ctx['can_manage'] = has_role(self.request.user, *GOVERNANCE_ADMIN_ROLES)
        return ctx


class CommitteeCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = GOVERNANCE_ADMIN_ROLES
    model = Committee
    form_class = CommitteeForm
    template_name = 'iqac/committee_form.html'
    success_url = reverse_lazy('iqac:committee_list')

    def form_valid(self, form):
        resp = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='Committee',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            request=self.request,
            details=f"Created committee {self.object.code} ({self.object.get_committee_type_display()})"
        )
        messages.success(self.request, f"Committee '{self.object.name}' created successfully.")
        return resp


class CommitteeUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = GOVERNANCE_ADMIN_ROLES
    model = Committee
    form_class = CommitteeForm
    template_name = 'iqac/committee_form.html'

    def get_success_url(self):
        return reverse('iqac:committee_detail', kwargs={'pk': self.object.pk})

    def form_valid(self, form):
        resp = super().form_valid(form)
        log_audit_event(
            action='UPDATE',
            model_name='Committee',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            request=self.request,
            details=f"Updated committee {self.object.code}"
        )
        messages.success(self.request, f"Committee '{self.object.name}' updated.")
        return resp


class CommitteeDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = STAFF_ROLES
    model = Committee
    template_name = 'iqac/committee_detail.html'
    context_object_name = 'committee'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['members'] = self.object.members.select_related('user').order_by('-is_active', 'role_in_committee')
        ctx['meetings'] = self.object.meetings.select_related('recorded_by', 'approved_by').order_by('-meeting_date')
        ctx['initiatives'] = self.object.quality_initiatives.select_related('lead_owner')
        ctx['member_form'] = CommitteeMemberForm()
        ctx['can_manage'] = has_role(self.request.user, *GOVERNANCE_ADMIN_ROLES)
        return ctx


class CommitteeMemberAddView(RoleRequiredMixin, View):
    allowed_roles = GOVERNANCE_ADMIN_ROLES

    def post(self, request, committee_id):
        committee = get_object_or_404(Committee, pk=committee_id)
        form = CommitteeMemberForm(request.POST)
        if form.is_valid():
            member = form.save(commit=False)
            member.committee = committee
            member.save()
            log_audit_event(
                action='CREATE',
                model_name='CommitteeMember',
                object_id=str(member.pk),
                object_repr=str(member),
                user=request.user,
                request=request,
                details=f"Added {member.display_name} to committee {committee.code}"
            )
            messages.success(request, f"Added '{member.display_name}' to {committee.code}.")
        else:
            for errs in form.errors.values():
                for err in errs:
                    messages.error(request, err)
        return redirect('iqac:committee_detail', pk=committee.pk)


class CommitteeMemberToggleView(RoleRequiredMixin, View):
    allowed_roles = GOVERNANCE_ADMIN_ROLES

    def post(self, request, pk):
        member = get_object_or_404(CommitteeMember, pk=pk)
        member.is_active = not member.is_active
        member.save()
        log_audit_event(
            action='UPDATE',
            model_name='CommitteeMember',
            object_id=str(member.pk),
            object_repr=str(member),
            user=request.user,
            request=request,
            details=f"Set membership active={member.is_active}"
        )
        messages.info(request, f"Updated status for '{member.display_name}'.")
        return redirect('iqac:committee_detail', pk=member.committee_id)


# =========================================================================
# Meetings, Minutes & Action Items
# =========================================================================

class MeetingListView(RoleRequiredMixin, ListView):
    allowed_roles = STAFF_ROLES
    model = CommitteeMeeting
    template_name = 'iqac/meeting_list.html'
    context_object_name = 'meetings'

    def get_queryset(self):
        qs = super().get_queryset().select_related('committee', 'recorded_by', 'approved_by')
        comm_id = self.request.GET.get('committee', '').strip()
        status = self.request.GET.get('status', '').strip()
        if comm_id:
            qs = qs.filter(committee_id=comm_id)
        if status:
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['committees'] = Committee.objects.filter(is_active=True)
        ctx['statuses'] = MeetingStatus.choices
        ctx['selected_committee'] = self.request.GET.get('committee', '')
        ctx['selected_status'] = self.request.GET.get('status', '')
        ctx['can_create'] = has_role(self.request.user, *EVENT_STAFF_ROLES)
        return ctx


class MeetingCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = EVENT_STAFF_ROLES
    model = CommitteeMeeting
    form_class = CommitteeMeetingForm
    template_name = 'iqac/meeting_form.html'

    def get_initial(self):
        initial = super().get_initial()
        comm_id = self.request.GET.get('committee')
        if comm_id:
            initial['committee'] = comm_id
        return initial

    def form_valid(self, form):
        form.instance.recorded_by = self.request.user
        if form.instance.minutes_of_meeting.strip():
            form.instance.status = MeetingStatus.MINUTES_DRAFT
        else:
            form.instance.status = MeetingStatus.SCHEDULED
        resp = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='CommitteeMeeting',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            request=self.request,
            details=f"Scheduled/recorded meeting {self.object.meeting_number}"
        )
        messages.success(self.request, f"Meeting '{self.object.meeting_number}' saved.")
        return resp

    def get_success_url(self):
        return reverse('iqac:meeting_detail', kwargs={'pk': self.object.pk})


class MeetingUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = EVENT_STAFF_ROLES
    model = CommitteeMeeting
    form_class = CommitteeMeetingForm
    template_name = 'iqac/meeting_form.html'

    def dispatch(self, request, *args, **kwargs):
        self.object = self.get_object()
        if self.object.status == MeetingStatus.APPROVED:
            messages.error(request, "Approved meeting minutes are permanently signed off and cannot be edited.")
            return redirect('iqac:meeting_detail', pk=self.object.pk)
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        if form.instance.minutes_of_meeting.strip() and form.instance.status == MeetingStatus.SCHEDULED:
            form.instance.status = MeetingStatus.MINUTES_DRAFT
        resp = super().form_valid(form)
        log_audit_event(
            action='UPDATE',
            model_name='CommitteeMeeting',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            request=self.request,
            details=f"Updated meeting {self.object.meeting_number}"
        )
        messages.success(self.request, f"Meeting '{self.object.meeting_number}' updated.")
        return resp

    def get_success_url(self):
        return reverse('iqac:meeting_detail', kwargs={'pk': self.object.pk})


class MeetingDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = STAFF_ROLES
    model = CommitteeMeeting
    template_name = 'iqac/meeting_detail.html'
    context_object_name = 'meeting'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['action_items'] = self.object.action_items.select_related('assigned_to').order_by('target_date')
        ctx['action_form'] = MeetingActionItemForm()
        ctx['can_approve'] = (
            has_role(self.request.user, *GOVERNANCE_ADMIN_ROLES) or
            self.object.committee.chairperson_id == self.request.user.id or
            self.object.committee.convener_id == self.request.user.id
        )
        ctx['can_edit'] = has_role(self.request.user, *EVENT_STAFF_ROLES) and self.object.status != MeetingStatus.APPROVED
        ctx['can_link_evidence'] = has_role(self.request.user, *GOVERNANCE_ADMIN_ROLES)
        return ctx


class MeetingApproveView(RoleRequiredMixin, View):
    allowed_roles = STAFF_ROLES

    def post(self, request, pk):
        meeting = get_object_or_404(CommitteeMeeting, pk=pk)
        is_authorized = (
            has_role(request.user, *GOVERNANCE_ADMIN_ROLES) or
            meeting.committee.chairperson_id == request.user.id or
            meeting.committee.convener_id == request.user.id
        )
        if not is_authorized:
            AuditEvent.log(
                action='PERMISSION_DENIED',
                user=request.user,
                request=request,
                resource_type='CommitteeMeeting',
                resource_id=str(meeting.pk),
                details=f"Unauthorized approval attempt on meeting {meeting.meeting_number}"
            )
            raise PermissionDenied("Only HOD, IQAC Coordinator, Principal, or Committee Chair/Convener can approve minutes.")

        if not meeting.minutes_of_meeting.strip():
            messages.error(request, "Cannot approve meeting: detailed minutes must be recorded first.")
            return redirect('iqac:meeting_detail', pk=meeting.pk)

        meeting.status = MeetingStatus.APPROVED
        meeting.approved_by = request.user
        meeting.approved_at = timezone.now()
        meeting.save()

        log_audit_event(
            action='APPROVE',
            model_name='CommitteeMeeting',
            object_id=str(meeting.pk),
            object_repr=str(meeting),
            user=request.user,
            request=request,
            details=f"Approved minutes for meeting {meeting.meeting_number}"
        )
        messages.success(request, f"Minutes for '{meeting.meeting_number}' formally approved and signed off.")
        return redirect('iqac:meeting_detail', pk=meeting.pk)


class ActionItemCreateView(RoleRequiredMixin, View):
    allowed_roles = EVENT_STAFF_ROLES

    def post(self, request, meeting_id):
        meeting = get_object_or_404(CommitteeMeeting, pk=meeting_id)
        form = MeetingActionItemForm(request.POST)
        if form.is_valid():
            item = form.save(commit=False)
            item.meeting = meeting
            item.save()
            log_audit_event(
                action='CREATE',
                model_name='MeetingActionItem',
                object_id=str(item.pk),
                object_repr=str(item),
                user=request.user,
                request=request,
                details=f"Created action item under {meeting.meeting_number}"
            )
            messages.success(request, "Action item assigned.")
        else:
            messages.error(request, "Invalid action item input.")
        return redirect('iqac:meeting_detail', pk=meeting.pk)


class ActionItemUpdateView(RoleRequiredMixin, View):
    allowed_roles = STAFF_ROLES

    def post(self, request, pk):
        item = get_object_or_404(MeetingActionItem.objects.select_related('meeting__committee'), pk=pk)
        # Record-level authorization: assignee, meeting recorder, or governance admin
        is_allowed = (
            item.assigned_to_id == request.user.id or
            item.meeting.recorded_by_id == request.user.id or
            has_role(request.user, *GOVERNANCE_ADMIN_ROLES)
        )
        if not is_allowed:
            AuditEvent.log(
                action='PERMISSION_DENIED',
                user=request.user,
                request=request,
                resource_type='MeetingActionItem',
                resource_id=str(item.pk),
                details="Unauthorized attempt to update another user's committee action item."
            )
            raise PermissionDenied("Only the assigned owner or an IQAC/HOD administrator can update this action item.")

        form = ActionItemStatusForm(request.POST, instance=item)
        if form.is_valid():
            updated = form.save(commit=False)
            if updated.status == ActionItemStatus.COMPLETED and not updated.completed_at:
                updated.completed_at = timezone.now()
            updated.save()
            log_audit_event(
                action='UPDATE',
                model_name='MeetingActionItem',
                object_id=str(updated.pk),
                object_repr=str(updated),
                user=request.user,
                request=request,
                details=f"Updated action item status to {updated.get_status_display()}"
            )
            messages.success(request, f"Action item updated to '{updated.get_status_display()}'.")
        else:
            for errs in form.errors.values():
                for err in errs:
                    messages.error(request, err)
        return redirect('iqac:meeting_detail', pk=item.meeting_id)


# =========================================================================
# Academic Events, Workshops, Seminars & FDPs
# =========================================================================

class AcademicEventListView(LoginRequiredMixin, ListView):
    model = AcademicEvent
    template_name = 'iqac/event_list.html'
    context_object_name = 'events'

    def get_queryset(self):
        qs = super().get_queryset().select_related(
            'academic_year', 'organizing_department', 'organizing_committee', 'coordinator'
        )
        cat = self.request.GET.get('category', '').strip()
        year_id = self.request.GET.get('year', '').strip()
        dept_id = self.request.GET.get('dept', '').strip()
        if cat:
            qs = qs.filter(category=cat)
        if year_id:
            qs = qs.filter(academic_year_id=year_id)
        if dept_id:
            qs = qs.filter(organizing_department_id=dept_id)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['categories'] = EventCategory.choices
        ctx['academic_years'] = AcademicYear.objects.all()
        ctx['departments'] = Department.objects.filter(is_active=True)
        ctx['selected_category'] = self.request.GET.get('category', '')
        ctx['selected_year'] = self.request.GET.get('year', '')
        ctx['selected_dept'] = self.request.GET.get('dept', '')
        ctx['can_create'] = has_role(self.request.user, *EVENT_STAFF_ROLES)
        return ctx


class AcademicEventCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = EVENT_STAFF_ROLES
    model = AcademicEvent
    form_class = AcademicEventForm
    template_name = 'iqac/event_form.html'

    def get_initial(self):
        initial = super().get_initial()
        initial['coordinator'] = self.request.user
        return initial

    def form_valid(self, form):
        resp = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='AcademicEvent',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            request=self.request,
            details=f"Created academic event ({self.object.get_category_display()}): {self.object.title}"
        )
        messages.success(self.request, f"Event '{self.object.title}' created.")
        return resp

    def get_success_url(self):
        return reverse('iqac:event_detail', kwargs={'pk': self.object.pk})


class AcademicEventUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = EVENT_STAFF_ROLES
    model = AcademicEvent
    form_class = AcademicEventForm
    template_name = 'iqac/event_form.html'

    def form_valid(self, form):
        resp = super().form_valid(form)
        log_audit_event(
            action='UPDATE',
            model_name='AcademicEvent',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            request=self.request,
            details=f"Updated academic event: {self.object.title}"
        )
        messages.success(self.request, f"Event '{self.object.title}' updated.")
        return resp

    def get_success_url(self):
        return reverse('iqac:event_detail', kwargs={'pk': self.object.pk})


class AcademicEventDetailView(LoginRequiredMixin, DetailView):
    model = AcademicEvent
    template_name = 'iqac/event_detail.html'
    context_object_name = 'event'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        parts = self.object.participations.select_related('user')
        ctx['participations'] = parts
        ctx['attended_count'] = parts.filter(attended=True).count()
        ctx['certificates_count'] = parts.filter(certificate_issued=True).count()
        avg_fb = parts.filter(feedback_rating__isnull=False).aggregate(avg=Avg('feedback_rating'))['avg']
        ctx['avg_feedback'] = round(float(avg_fb), 2) if avg_fb is not None else None
        ctx['participation_form'] = EventParticipationForm()
        ctx['can_manage'] = has_role(self.request.user, *EVENT_STAFF_ROLES)
        ctx['can_approve'] = has_role(self.request.user, *GOVERNANCE_ADMIN_ROLES)
        return ctx


class AcademicEventApproveView(RoleRequiredMixin, View):
    allowed_roles = GOVERNANCE_ADMIN_ROLES

    def post(self, request, pk):
        event = get_object_or_404(AcademicEvent, pk=pk)
        if not event.outcomes_summary.strip():
            messages.error(request, "Outcomes summary must be documented before approving the event report.")
            return redirect('iqac:event_detail', pk=event.pk)

        event.status = EventStatus.REPORT_APPROVED
        event.approved_by = request.user
        event.approved_at = timezone.now()
        event.save()

        log_audit_event(
            action='APPROVE',
            model_name='AcademicEvent',
            object_id=str(event.pk),
            object_repr=str(event),
            user=request.user,
            request=request,
            details=f"Approved completion report for event: {event.title}"
        )
        messages.success(request, f"Event report for '{event.title}' verified and approved.")
        return redirect('iqac:event_detail', pk=event.pk)


class EventParticipationAddView(RoleRequiredMixin, View):
    allowed_roles = EVENT_STAFF_ROLES

    def post(self, request, event_id):
        event = get_object_or_404(AcademicEvent, pk=event_id)
        form = EventParticipationForm(request.POST)
        if form.is_valid():
            part = form.save(commit=False)
            part.event = event
            part.save()
            log_audit_event(
                action='CREATE',
                model_name='EventParticipation',
                object_id=str(part.pk),
                object_repr=str(part),
                user=request.user,
                request=request,
                details=f"Recorded participant '{part.participant_name}' for {event.title}"
            )
            messages.success(request, f"Participant '{part.participant_name}' recorded.")
        else:
            for errs in form.errors.values():
                for err in errs:
                    messages.error(request, err)
        return redirect('iqac:event_detail', pk=event.pk)


class EventParticipationExportCSVView(RoleRequiredMixin, View):
    allowed_roles = STAFF_ROLES

    def get(self, request, pk):
        event = get_object_or_404(AcademicEvent, pk=pk)
        log_audit_event(
            action='EXPORT',
            model_name='AcademicEvent',
            object_id=str(event.pk),
            object_repr=str(event),
            user=request.user,
            request=request,
            details=f"Exported CSV participation register for event {event.title}"
        )
        return export_event_participation_csv(event)


# =========================================================================
# Quality Initiatives & NBA Evidence Linkage
# =========================================================================

class QualityInitiativeListView(RoleRequiredMixin, ListView):
    allowed_roles = STAFF_ROLES
    model = QualityInitiative
    template_name = 'iqac/initiative_list.html'
    context_object_name = 'initiatives'

    def get_queryset(self):
        qs = super().get_queryset().select_related(
            'academic_year', 'committee', 'department', 'lead_owner', 'linked_evidence'
        )
        cat = self.request.GET.get('category', '').strip()
        status = self.request.GET.get('status', '').strip()
        if cat:
            qs = qs.filter(category=cat)
        if status:
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['categories'] = InitiativeCategory.choices
        ctx['statuses'] = InitiativeStatus.choices
        ctx['selected_category'] = self.request.GET.get('category', '')
        ctx['selected_status'] = self.request.GET.get('status', '')
        ctx['can_manage'] = has_role(self.request.user, *EVENT_STAFF_ROLES)
        ctx['can_link_evidence'] = has_role(self.request.user, *GOVERNANCE_ADMIN_ROLES)
        return ctx


class QualityInitiativeCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = EVENT_STAFF_ROLES
    model = QualityInitiative
    form_class = QualityInitiativeForm
    template_name = 'iqac/initiative_form.html'
    success_url = reverse_lazy('iqac:initiative_list')

    def get_initial(self):
        initial = super().get_initial()
        initial['lead_owner'] = self.request.user
        return initial

    def form_valid(self, form):
        resp = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='QualityInitiative',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            request=self.request,
            details=f"Logged quality initiative: {self.object.title}"
        )
        messages.success(self.request, f"Quality initiative '{self.object.title}' created.")
        return resp


class QualityInitiativeUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = EVENT_STAFF_ROLES
    model = QualityInitiative
    form_class = QualityInitiativeForm
    template_name = 'iqac/initiative_form.html'
    success_url = reverse_lazy('iqac:initiative_list')

    def form_valid(self, form):
        if form.instance.status in [InitiativeStatus.IMPLEMENTED, InitiativeStatus.SUSTAINED] and not form.instance.approved_by:
            if has_role(self.request.user, *GOVERNANCE_ADMIN_ROLES):
                form.instance.approved_by = self.request.user
        resp = super().form_valid(form)
        log_audit_event(
            action='UPDATE',
            model_name='QualityInitiative',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            request=self.request,
            details=f"Updated quality initiative '{self.object.title}' ({self.object.get_status_display()})"
        )
        messages.success(self.request, f"Quality initiative '{self.object.title}' updated.")
        return resp


class CreateNBAEvidenceFromIQACView(RoleRequiredMixin, View):
    """
    Reuses apps.obe.NBAEvidenceRecord by promoting an approved IQAC Meeting,
    Academic Event/FDP, or Quality Initiative directly into the NBA Evidence Vault.
    """
    allowed_roles = GOVERNANCE_ADMIN_ROLES

    def post(self, request, source_type, pk):
        program = Program.objects.filter(is_active=True).first()
        scheme = AcademicRegulationScheme.objects.first()
        if not program or not scheme:
            messages.error(request, "Cannot link NBA Evidence: configure at least one Program and VTU Scheme first.")
            return redirect('iqac:dashboard')

        if source_type == 'meeting':
            obj = get_object_or_404(CommitteeMeeting, pk=pk)
            criterion = "Criterion 10: Governance, Institutional Support & Quality"
            sub_criterion = f"{obj.committee.get_committee_type_display()} Minutes"
            title = f"{obj.committee.code} Minutes: {obj.title} ({obj.meeting_number})"
            description = f"Approved meeting minutes ({obj.meeting_date}). Resolutions: {obj.resolutions or obj.agenda}"
            redirect_url = reverse('iqac:meeting_detail', kwargs={'pk': obj.pk})
            if obj.committee.department:
                dept_prog = obj.committee.department.programs.first()
                if dept_prog:
                    program = dept_prog
        elif source_type == 'event':
            obj = get_object_or_404(AcademicEvent, pk=pk)
            criterion = obj.nba_criterion_hint or "Criterion 5: Faculty Information & Teaching-Learning"
            sub_criterion = obj.get_category_display()
            title = f"{obj.get_category_display()}: {obj.title}"
            description = f"Conducted {obj.start_date} to {obj.end_date}. Resource person: {obj.resource_person}. Outcomes: {obj.outcomes_summary or obj.objectives}"
            redirect_url = reverse('iqac:event_detail', kwargs={'pk': obj.pk})
            if obj.organizing_department:
                dept_prog = obj.organizing_department.programs.first()
                if dept_prog:
                    program = dept_prog
        elif source_type == 'initiative':
            obj = get_object_or_404(QualityInitiative, pk=pk)
            criterion = "Criterion 7: Continuous Improvement"
            sub_criterion = obj.get_category_display()
            title = f"IQAC Quality Initiative: {obj.title}"
            description = f"Problem: {obj.problem_statement} | Impact: {obj.impact_evidence or obj.action_plan}"
            redirect_url = reverse('iqac:initiative_list')
            if obj.department:
                dept_prog = obj.department.programs.first()
                if dept_prog:
                    program = dept_prog
        else:
            messages.error(request, "Unsupported IQAC evidence source type.")
            return redirect('iqac:dashboard')

        if obj.linked_evidence:
            messages.info(request, f"Already linked to NBA Evidence Record #{obj.linked_evidence_id}.")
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
            review_remarks=f"Auto-linked from verified IQAC {source_type} record #{obj.pk}."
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
            details=f"Generated NBA Evidence #{evidence.pk} from IQAC {source_type} #{obj.pk}"
        )
        messages.success(request, f"Promoted to NBA Evidence Vault as '{evidence.title}'.")
        return redirect(redirect_url)


# =========================================================================
# Versioned IQAC Annual Reports
# =========================================================================

class IQACAnnualReportListView(RoleRequiredMixin, ListView):
    allowed_roles = STAFF_ROLES
    model = IQACAnnualReport
    template_name = 'iqac/annual_report_list.html'
    context_object_name = 'reports'

    def get_queryset(self):
        return super().get_queryset().select_related('academic_year', 'created_by', 'approved_by')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['generate_form'] = IQACAnnualReportGenerateForm()
        ctx['can_generate'] = has_role(self.request.user, *GOVERNANCE_ADMIN_ROLES)
        return ctx


class IQACAnnualReportGenerateView(RoleRequiredMixin, View):
    allowed_roles = GOVERNANCE_ADMIN_ROLES

    def post(self, request):
        form = IQACAnnualReportGenerateForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Please select a valid Academic Year.")
            return redirect('iqac:report_list')

        year = form.cleaned_data['academic_year']
        custom_title = form.cleaned_data['title'].strip()
        narrative = form.cleaned_data['executive_narrative'].strip()

        with transaction.atomic():
            latest = IQACAnnualReport.objects.filter(academic_year=year).order_by('-version').first()
            next_version = (latest.version + 1) if latest else 1
            summary = compile_annual_report_summary(year)

            report = IQACAnnualReport.objects.create(
                title=custom_title or f"IQAC Annual Quality Report ({year.name})",
                academic_year=year,
                version=next_version,
                status=AnnualReportStatus.DRAFT,
                is_locked=False,
                compiled_summary=summary,
                executive_narrative=narrative,
                created_by=request.user
            )
            log_audit_event(
                action='CREATE',
                model_name='IQACAnnualReport',
                object_id=str(report.pk),
                object_repr=str(report),
                user=request.user,
                request=request,
                details=f"Compiled IQAC Annual Report v{report.version} for {year.name}"
            )

        messages.success(request, f"Compiled IQAC Annual Report v{report.version} for {year.name}.")
        return redirect('iqac:report_detail', pk=report.pk)


class IQACAnnualReportDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = STAFF_ROLES
    model = IQACAnnualReport
    template_name = 'iqac/annual_report_detail.html'
    context_object_name = 'report'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['summary'] = self.object.compiled_summary or {}
        ctx['can_approve'] = has_role(self.request.user, Role.SUPER_ADMIN, Role.PRINCIPAL, Role.IQAC_NBA)
        return ctx


class IQACAnnualReportApproveView(RoleRequiredMixin, View):
    allowed_roles = (Role.SUPER_ADMIN, Role.PRINCIPAL, Role.IQAC_NBA)

    def post(self, request, pk):
        report = get_object_or_404(IQACAnnualReport, pk=pk)
        if report.is_locked:
            messages.info(request, "This annual report is already approved and locked.")
            return redirect('iqac:report_detail', pk=report.pk)

        report.freeze(request.user)
        log_audit_event(
            action='APPROVE',
            model_name='IQACAnnualReport',
            object_id=str(report.pk),
            object_repr=str(report),
            user=request.user,
            request=request,
            details=f"Approved and locked IQAC Annual Report v{report.version} ({report.academic_year.name})"
        )
        messages.success(request, f"IQAC Annual Report v{report.version} approved and permanently locked.")
        return redirect('iqac:report_detail', pk=report.pk)


class IQACAnnualReportExportCSVView(RoleRequiredMixin, View):
    allowed_roles = STAFF_ROLES

    def get(self, request, pk):
        report = get_object_or_404(IQACAnnualReport, pk=pk)
        log_audit_event(
            action='EXPORT',
            model_name='IQACAnnualReport',
            object_id=str(report.pk),
            object_repr=str(report),
            user=request.user,
            request=request,
            details=f"Exported IQAC Annual Report v{report.version} CSV"
        )
        return export_annual_report_csv(report)
