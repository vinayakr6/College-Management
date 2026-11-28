"""
Models for Phase 9 Module 5: Notices, Student Requests & In-App Notifications.
Implements targeted institutional circulars, multi-stage request/approval
workflows with audit logs, and recipient-scoped in-app notifications.
"""

from django.db import models, transaction
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import Role
from apps.institution.models import Cohort, Department, Program
from apps.students.models import StudentProfile


class NoticeCategory(models.TextChoices):
    ACADEMIC = 'ACADEMIC', _('Academic Calendar & Timetables')
    EXAMINATION = 'EXAMINATION', _('CIE & SEE Examinations')
    PLACEMENT = 'PLACEMENT', _('Training & Placements')
    IQAC_NBA = 'IQAC_NBA', _('IQAC & NBA Accreditation')
    EVENT = 'EVENT', _('Workshops, FDPs & Events')
    ADMINISTRATIVE = 'ADMINISTRATIVE', _('General Administration')


class NoticePriority(models.TextChoices):
    NORMAL = 'NORMAL', _('Normal')
    IMPORTANT = 'IMPORTANT', _('Important')
    URGENT = 'URGENT', _('Urgent')


class NoticeStatus(models.TextChoices):
    DRAFT = 'DRAFT', _('Draft')
    PUBLISHED = 'PUBLISHED', _('Published')
    ARCHIVED = 'ARCHIVED', _('Archived')


class AudienceRole(models.TextChoices):
    ALL = 'ALL', _('All Students, Faculty & Staff')
    STUDENTS_ONLY = 'STUDENTS_ONLY', _('Students Only')
    FACULTY_STAFF_ONLY = 'FACULTY_STAFF_ONLY', _('Faculty & Staff Only')
    HOD_ADMIN_ONLY = 'HOD_ADMIN_ONLY', _('HODs, IQAC & Administration Only')


class Notice(models.Model):
    """
    Targeted circular / notice scoped by audience role, department, program, or cohort.
    """
    reference_number = models.CharField(max_length=50, unique=True)
    title = models.CharField(max_length=255)
    category = models.CharField(
        max_length=20,
        choices=NoticeCategory.choices,
        default=NoticeCategory.ACADEMIC
    )
    priority = models.CharField(
        max_length=15,
        choices=NoticePriority.choices,
        default=NoticePriority.NORMAL
    )
    body = models.TextField()
    audience_role = models.CharField(
        max_length=25,
        choices=AudienceRole.choices,
        default=AudienceRole.ALL
    )
    target_department = models.ForeignKey(
        Department,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='targeted_notices',
        help_text=_("Leave blank for institution-wide notice.")
    )
    target_program = models.ForeignKey(
        Program,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='targeted_notices'
    )
    target_cohort = models.ForeignKey(
        Cohort,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='targeted_notices'
    )
    status = models.CharField(
        max_length=15,
        choices=NoticeStatus.choices,
        default=NoticeStatus.DRAFT
    )
    valid_until = models.DateField(null=True, blank=True)
    is_pinned = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='created_notices'
    )
    approved_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='published_notices'
    )
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-is_pinned', '-published_at', '-created_at']
        verbose_name = _("Targeted Notice")
        verbose_name_plural = _("Targeted Notices")

    def is_visible_to(self, user):
        """
        Determines server-side whether a user is authorized to view this notice.
        """
        if not user.is_authenticated:
            return False
        profile = getattr(user, 'profile', None)
        role = profile.role if profile else Role.STUDENT

        # Admins & authors can inspect drafts/archived
        if user.is_superuser or role in [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.IQAC_NBA] or self.created_by_id == user.id:
            return True

        if self.status != NoticeStatus.PUBLISHED:
            return False

        if self.audience_role == AudienceRole.HOD_ADMIN_ONLY and role not in [Role.HOD, Role.PRINCIPAL, Role.SUPER_ADMIN, Role.IQAC_NBA, Role.AUDITOR]:
            return False
        if self.audience_role == AudienceRole.FACULTY_STAFF_ONLY and role == Role.STUDENT:
            return False
        if self.audience_role == AudienceRole.STUDENTS_ONLY and role != Role.STUDENT:
            # Staff in target department or HODs can still see student circulars
            if role not in [Role.HOD, Role.FACULTY, Role.EXAM_CELL]:
                return False

        # Scope filtering for students
        stu = getattr(user, 'student_profile', None)
        if role == Role.STUDENT and stu:
            if self.target_department_id and stu.program.department_id != self.target_department_id:
                return False
            if self.target_program_id and stu.program_id != self.target_program_id:
                return False
            if self.target_cohort_id and stu.cohort_id != self.target_cohort_id:
                return False

        return True

    def get_target_recipients(self):
        """Returns User queryset matching notice targeting criteria."""
        users = User.objects.filter(is_active=True).select_related('profile', 'student_profile')
        if self.audience_role == AudienceRole.STUDENTS_ONLY:
            users = users.filter(profile__role=Role.STUDENT)
        elif self.audience_role == AudienceRole.FACULTY_STAFF_ONLY:
            users = users.exclude(profile__role=Role.STUDENT)
        elif self.audience_role == AudienceRole.HOD_ADMIN_ONLY:
            users = users.filter(profile__role__in=[Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.IQAC_NBA])

        matched = []
        for u in users:
            if self.is_visible_to(u):
                matched.append(u)
        return matched

    @transaction.atomic
    def publish_and_notify(self, publisher, target_url=""):
        self.status = NoticeStatus.PUBLISHED
        self.approved_by = publisher
        self.published_at = timezone.now()
        self.save()

        recipients = self.get_target_recipients()
        notifications = [
            InAppNotification(
                recipient=u,
                notification_type=NotificationType.NOTICE_ALERT,
                title=f"[{self.get_priority_display()}] {self.title}",
                message=f"Circular {self.reference_number}: {self.body[:140]}",
                target_url=target_url
            )
            for u in recipients
        ]
        if notifications:
            InAppNotification.objects.bulk_create(notifications)
        return len(notifications)

    def __str__(self):
        return f"[{self.reference_number}] {self.title} ({self.get_status_display()})"


class RequestType(models.TextChoices):
    BONAFIDE = 'BONAFIDE', _('Bonafide / Study Certificate')
    NOC_INTERNSHIP = 'NOC_INTERNSHIP', _('Internship / Hackathon NOC')
    DUTY_LEAVE = 'DUTY_LEAVE', _('On-Duty / Event Attendance Condonation')
    TRANSCRIPT_COPY = 'TRANSCRIPT_COPY', _('Official Marks / Transcript Verification')
    LAB_IT_ACCESS = 'LAB_IT_ACCESS', _('Extended Lab / IT Resource Access')
    GRIEVANCE_GENERAL = 'GRIEVANCE_GENERAL', _('Academic / Campus Service Request')


class RequestStatus(models.TextChoices):
    SUBMITTED = 'SUBMITTED', _('Submitted')
    UNDER_REVIEW = 'UNDER_REVIEW', _('Under Review')
    HOD_ENDORSED = 'HOD_ENDORSED', _('Endorsed by Faculty / HOD')
    APPROVED = 'APPROVED', _('Approved')
    REJECTED = 'REJECTED', _('Rejected')
    CANCELLED = 'CANCELLED', _('Cancelled by Requester')


class ServiceRequest(models.Model):
    """
    Persisted formal request/approval workflow with status transitions,
    mandatory rejection remarks, action history log, and automatic notifications.
    """
    request_code = models.CharField(max_length=40, unique=True, blank=True)
    requester = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='submitted_service_requests'
    )
    student_profile = models.ForeignKey(
        StudentProfile,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='service_requests'
    )
    department = models.ForeignKey(
        Department,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='service_requests'
    )
    request_type = models.CharField(
        max_length=25,
        choices=RequestType.choices,
        default=RequestType.BONAFIDE
    )
    subject = models.CharField(max_length=255)
    justification = models.TextField()
    needed_by_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=RequestStatus.choices,
        default=RequestStatus.SUBMITTED
    )
    assigned_reviewer = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='assigned_service_requests'
    )
    decision_remarks = models.TextField(blank=True)
    decided_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='decided_service_requests'
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = _("Service Request")
        verbose_name_plural = _("Service Requests")

    def clean(self):
        super().clean()
        if self.status == RequestStatus.REJECTED and not self.decision_remarks.strip():
            raise ValidationError(
                {'decision_remarks': _("Decision remarks are mandatory when rejecting a request.")}
            )

    def save(self, *args, **kwargs):
        if not self.request_code:
            ts = timezone.now().strftime('%Y%m%d%H%M%S')
            count = ServiceRequest.objects.count() + 1
            self.request_code = f"REQ-{ts}-{count:03d}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"[{self.request_code}] {self.subject} ({self.get_status_display()})"


class RequestActionLog(models.Model):
    """
    Immutable audit log of state changes and reviewer remarks on a ServiceRequest.
    """
    service_request = models.ForeignKey(
        ServiceRequest,
        on_delete=models.CASCADE,
        related_name='action_logs'
    )
    actor = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='service_request_actions'
    )
    from_status = models.CharField(max_length=20, blank=True)
    to_status = models.CharField(max_length=20)
    comments = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']
        verbose_name = _("Request Action Log")
        verbose_name_plural = _("Request Action Logs")


class NotificationType(models.TextChoices):
    NOTICE_ALERT = 'NOTICE_ALERT', _('Official Circular / Notice')
    REQUEST_UPDATE = 'REQUEST_UPDATE', _('Request Workflow Update')
    ACTION_REQUIRED = 'ACTION_REQUIRED', _('Approval / Review Action Required')
    SYSTEM = 'SYSTEM', _('System Notification')


class InAppNotification(models.Model):
    """
    Recipient-isolated in-app notification inbox item.
    """
    recipient = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='in_app_notifications'
    )
    notification_type = models.CharField(
        max_length=20,
        choices=NotificationType.choices,
        default=NotificationType.SYSTEM
    )
    title = models.CharField(max_length=255)
    message = models.TextField()
    target_url = models.CharField(max_length=300, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['is_read', '-created_at']
        verbose_name = _("In-App Notification")
        verbose_name_plural = _("In-App Notifications")

    def mark_read(self):
        if not self.is_read:
            self.is_read = True
            self.read_at = timezone.now()
            self.save(update_fields=['is_read', 'read_at'])

    def __str__(self):
        return f"To {self.recipient.username}: {self.title} ({'Read' if self.is_read else 'Unread'})"
