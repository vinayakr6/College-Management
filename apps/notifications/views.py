"""
Views for Phase 9 Module 5: Notices, Student Requests & In-App Notifications.
Implements audience-targeted circulars with automatic notification fan-out,
persisted request/approval workflows, recipient-isolated notifications, and CSV exports.
"""

import csv
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, DetailView, ListView, TemplateView, View

from apps.accounts.models import AuditEvent, Role, log_audit_event
from apps.accounts.permissions import RoleRequiredMixin, has_role

from .forms import NoticeForm, ServiceRequestDecisionForm, ServiceRequestForm
from .models import (
    InAppNotification, Notice, NoticeCategory, NoticeStatus,
    NotificationType, RequestActionLog, RequestStatus, ServiceRequest
)


STAFF_ROLES = (
    Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD,
    Role.IQAC_NBA, Role.FACULTY, Role.EXAM_CELL, Role.AUDITOR
)
NOTICE_CREATE_ROLES = (
    Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA, Role.FACULTY, Role.EXAM_CELL
)
NOTICE_PUBLISH_ROLES = (
    Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA, Role.EXAM_CELL
)
REQUEST_REVIEW_ROLES = (
    Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA, Role.FACULTY, Role.EXAM_CELL
)


class NotificationsHomeView(LoginRequiredMixin, TemplateView):
    """
    Personal Notifications Inbox + Recent Visible Notices + Active Service Requests summary.
    """
    template_name = 'notifications/inbox.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        inbox = InAppNotification.objects.filter(recipient=self.request.user)
        ctx['notifications'] = inbox[:30]
        ctx['unread_count'] = inbox.filter(is_read=False).count()

        all_notices = Notice.objects.all().select_related('target_department', 'created_by')
        ctx['visible_notices'] = [n for n in all_notices if n.is_visible_to(self.request.user)][:6]

        if has_role(self.request.user, *STAFF_ROLES):
            ctx['recent_requests'] = ServiceRequest.objects.select_related('requester', 'department')[:6]
        else:
            ctx['recent_requests'] = ServiceRequest.objects.filter(requester=self.request.user)[:6]

        ctx['can_create_notice'] = has_role(self.request.user, *NOTICE_CREATE_ROLES)
        ctx['is_staff_user'] = has_role(self.request.user, *STAFF_ROLES)
        return ctx


class MarkNotificationReadView(LoginRequiredMixin, View):
    def post(self, request, pk):
        notif = get_object_or_404(InAppNotification, pk=pk)
        if notif.recipient_id != request.user.id:
            AuditEvent.log(
                action='PERMISSION_DENIED',
                user=request.user,
                request=request,
                resource_type='InAppNotification',
                resource_id=str(notif.pk),
                details="Attempted to mark another user's notification as read."
            )
            raise PermissionDenied("You cannot modify another user's notification.")
        notif.mark_read()
        if notif.target_url and notif.target_url.startswith('/'):
            return redirect(notif.target_url)
        return redirect('notifications:inbox')


class MarkAllNotificationsReadView(LoginRequiredMixin, View):
    def post(self, request):
        now = timezone.now()
        updated = InAppNotification.objects.filter(recipient=request.user, is_read=False).update(
            is_read=True, read_at=now
        )
        messages.success(request, f"Marked {updated} notification(s) as read.")
        return redirect('notifications:inbox')


# =========================================================================
# Targeted Notices & Circulars
# =========================================================================

class NoticeListView(LoginRequiredMixin, ListView):
    model = Notice
    template_name = 'notifications/notice_list.html'
    context_object_name = 'notices'

    def get_queryset(self):
        qs = super().get_queryset().select_related(
            'target_department', 'target_program', 'target_cohort', 'created_by'
        )
        cat = self.request.GET.get('category', '').strip()
        if cat:
            qs = qs.filter(category=cat)
        return [n for n in qs if n.is_visible_to(self.request.user)]

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['categories'] = NoticeCategory.choices
        ctx['selected_category'] = self.request.GET.get('category', '')
        ctx['can_create'] = has_role(self.request.user, *NOTICE_CREATE_ROLES)
        ctx['can_publish'] = has_role(self.request.user, *NOTICE_PUBLISH_ROLES)
        return ctx


class NoticeCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = NOTICE_CREATE_ROLES
    model = Notice
    form_class = NoticeForm
    template_name = 'notifications/notice_form.html'

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        form.instance.status = NoticeStatus.DRAFT
        resp = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='Notice',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            request=self.request,
            details=f"Drafted notice {self.object.reference_number}: {self.object.title}"
        )
        messages.success(self.request, f"Circular '{self.object.reference_number}' saved as draft.")
        return resp

    def get_success_url(self):
        return reverse('notifications:notice_detail', kwargs={'pk': self.object.pk})


class NoticeDetailView(LoginRequiredMixin, DetailView):
    model = Notice
    template_name = 'notifications/notice_detail.html'
    context_object_name = 'notice'

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        self.object = self.get_object()
        if not self.object.is_visible_to(request.user):
            AuditEvent.log(
                action='PERMISSION_DENIED',
                user=request.user,
                request=request,
                resource_type='Notice',
                resource_id=str(self.object.pk),
                details=f"Unauthorized view attempt on targeted/draft notice {self.object.reference_number}."
            )
            raise PermissionDenied("You are not in the target audience for this notice.")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['can_publish'] = has_role(self.request.user, *NOTICE_PUBLISH_ROLES)
        return ctx


class NoticePublishView(RoleRequiredMixin, View):
    allowed_roles = NOTICE_PUBLISH_ROLES

    def post(self, request, pk):
        notice = get_object_or_404(Notice, pk=pk)
        target_url = reverse('notifications:notice_detail', kwargs={'pk': notice.pk})
        notified_count = notice.publish_and_notify(request.user, target_url=target_url)

        log_audit_event(
            action='APPROVE',
            model_name='Notice',
            object_id=str(notice.pk),
            object_repr=str(notice),
            user=request.user,
            request=request,
            details=f"Published notice {notice.reference_number} and notified {notified_count} targeted user(s)"
        )
        messages.success(
            request,
            f"Circular '{notice.reference_number}' published and dispatched to {notified_count} targeted recipient(s)."
        )
        return redirect('notifications:notice_detail', pk=notice.pk)


# =========================================================================
# Student / Staff Service Requests & Approval Workflow
# =========================================================================

class ServiceRequestListView(LoginRequiredMixin, ListView):
    model = ServiceRequest
    template_name = 'notifications/request_list.html'
    context_object_name = 'requests_list'

    def get_queryset(self):
        qs = super().get_queryset().select_related('requester', 'department', 'assigned_reviewer')
        if not has_role(self.request.user, *STAFF_ROLES):
            qs = qs.filter(requester=self.request.user)
        status = self.request.GET.get('status', '').strip()
        if status:
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['statuses'] = RequestStatus.choices
        ctx['selected_status'] = self.request.GET.get('status', '')
        ctx['is_staff_user'] = has_role(self.request.user, *STAFF_ROLES)
        return ctx


class ServiceRequestCreateView(LoginRequiredMixin, CreateView):
    model = ServiceRequest
    form_class = ServiceRequestForm
    template_name = 'notifications/request_form.html'

    def form_valid(self, form):
        with transaction.atomic():
            form.instance.requester = self.request.user
            stu = getattr(self.request.user, 'student_profile', None)
            if stu:
                form.instance.student_profile = stu
                if not form.instance.department:
                    form.instance.department = stu.program.department
            form.instance.status = RequestStatus.SUBMITTED
            resp = super().form_valid(form)

            RequestActionLog.objects.create(
                service_request=self.object,
                actor=self.request.user,
                from_status='',
                to_status=RequestStatus.SUBMITTED,
                comments=f"Submitted {self.object.get_request_type_display()} request."
            )

            if self.object.assigned_reviewer:
                InAppNotification.objects.create(
                    recipient=self.object.assigned_reviewer,
                    notification_type=NotificationType.ACTION_REQUIRED,
                    title=f"Approval Needed: {self.object.request_code}",
                    message=f"{self.request.user.username} submitted: {self.object.subject}",
                    target_url=reverse('notifications:request_detail', kwargs={'pk': self.object.pk})
                )

            log_audit_event(
                action='CREATE',
                model_name='ServiceRequest',
                object_id=str(self.object.pk),
                object_repr=str(self.object),
                user=self.request.user,
                request=self.request,
                details=f"Submitted service request {self.object.request_code} ({self.object.get_request_type_display()})"
            )

        messages.success(self.request, f"Request '{self.object.request_code}' submitted successfully.")
        return resp

    def get_success_url(self):
        return reverse('notifications:request_detail', kwargs={'pk': self.object.pk})


class ServiceRequestDetailView(LoginRequiredMixin, DetailView):
    model = ServiceRequest
    template_name = 'notifications/request_detail.html'
    context_object_name = 'req_obj'

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        self.object = self.get_object()
        is_allowed = (
            self.object.requester_id == request.user.id or
            self.object.assigned_reviewer_id == request.user.id or
            has_role(request.user, *STAFF_ROLES)
        )
        if not is_allowed:
            AuditEvent.log(
                action='PERMISSION_DENIED',
                user=request.user,
                request=request,
                resource_type='ServiceRequest',
                resource_id=str(self.object.pk),
                details=f"Unauthorized view attempt on another user's request {self.object.request_code}."
            )
            raise PermissionDenied("You cannot view another user's service request.")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['action_logs'] = self.object.action_logs.select_related('actor')
        ctx['decision_form'] = ServiceRequestDecisionForm()
        ctx['can_decide'] = (
            has_role(self.request.user, *REQUEST_REVIEW_ROLES) and
            self.object.status not in [RequestStatus.APPROVED, RequestStatus.REJECTED, RequestStatus.CANCELLED]
        )
        ctx['can_cancel'] = (
            self.object.requester_id == self.request.user.id and
            self.object.status in [RequestStatus.SUBMITTED, RequestStatus.UNDER_REVIEW]
        )
        return ctx


class ServiceRequestProcessView(RoleRequiredMixin, View):
    allowed_roles = REQUEST_REVIEW_ROLES

    def post(self, request, pk):
        req_obj = get_object_or_404(ServiceRequest, pk=pk)
        if req_obj.status in [RequestStatus.APPROVED, RequestStatus.REJECTED, RequestStatus.CANCELLED]:
            messages.error(request, "This request is already finalized.")
            return redirect('notifications:request_detail', pk=req_obj.pk)

        form = ServiceRequestDecisionForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Invalid decision parameters.")
            return redirect('notifications:request_detail', pk=req_obj.pk)

        new_status = form.cleaned_data['status']
        remarks = form.cleaned_data['decision_remarks'].strip()
        old_status = req_obj.status

        req_obj.status = new_status
        req_obj.decision_remarks = remarks
        if new_status in [RequestStatus.APPROVED, RequestStatus.REJECTED]:
            req_obj.decided_by = request.user
            req_obj.decided_at = timezone.now()

        try:
            req_obj.full_clean()
        except ValidationError as exc:
            for errs in exc.message_dict.values():
                for err in errs:
                    messages.error(request, err)
            return redirect('notifications:request_detail', pk=req_obj.pk)

        with transaction.atomic():
            req_obj.save()
            RequestActionLog.objects.create(
                service_request=req_obj,
                actor=request.user,
                from_status=old_status,
                to_status=new_status,
                comments=remarks
            )
            InAppNotification.objects.create(
                recipient=req_obj.requester,
                notification_type=NotificationType.REQUEST_UPDATE,
                title=f"Request {req_obj.request_code}: {req_obj.get_status_display()}",
                message=remarks or f"Your request '{req_obj.subject}' was updated to {req_obj.get_status_display()}.",
                target_url=reverse('notifications:request_detail', kwargs={'pk': req_obj.pk})
            )
            log_audit_event(
                action='APPROVE' if new_status == RequestStatus.APPROVED else 'UPDATE',
                model_name='ServiceRequest',
                object_id=str(req_obj.pk),
                object_repr=str(req_obj),
                user=request.user,
                request=request,
                details=f"Processed request {req_obj.request_code}: {old_status} -> {new_status}"
            )

        messages.success(request, f"Request '{req_obj.request_code}' marked as '{req_obj.get_status_display()}'.")
        return redirect('notifications:request_detail', pk=req_obj.pk)


class ServiceRequestCancelView(LoginRequiredMixin, View):
    def post(self, request, pk):
        req_obj = get_object_or_404(ServiceRequest, pk=pk)
        if req_obj.requester_id != request.user.id:
            raise PermissionDenied("Only the original requester can cancel this request.")
        if req_obj.status not in [RequestStatus.SUBMITTED, RequestStatus.UNDER_REVIEW]:
            messages.error(request, "Finalized or endorsed requests cannot be cancelled.")
            return redirect('notifications:request_detail', pk=req_obj.pk)

        old_status = req_obj.status
        req_obj.status = RequestStatus.CANCELLED
        req_obj.save(update_fields=['status'])
        RequestActionLog.objects.create(
            service_request=req_obj,
            actor=request.user,
            from_status=old_status,
            to_status=RequestStatus.CANCELLED,
            comments="Cancelled by requester."
        )
        messages.info(request, f"Request '{req_obj.request_code}' cancelled.")
        return redirect('notifications:request_detail', pk=req_obj.pk)


class ExportServiceRequestsCSVView(RoleRequiredMixin, View):
    allowed_roles = STAFF_ROLES

    def get(self, request):
        log_audit_event(
            action='EXPORT',
            model_name='ServiceRequest',
            user=request.user,
            request=request,
            details="Exported service requests ledger CSV"
        )
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="service_requests_ledger.csv"'
        writer = csv.writer(response)
        writer.writerow([
            'Request Code', 'Type', 'Subject', 'Requester', 'Department',
            'Status', 'Decided By', 'Decision Remarks', 'Created At'
        ])
        for r in ServiceRequest.objects.select_related('requester', 'department', 'decided_by'):
            writer.writerow([
                r.request_code,
                r.get_request_type_display(),
                r.subject,
                r.requester.username,
                r.department.code if r.department else 'Central',
                r.get_status_display(),
                r.decided_by.username if r.decided_by else '-',
                r.decision_remarks,
                r.created_at.strftime('%Y-%m-%d %H:%M'),
            ])
        return response
