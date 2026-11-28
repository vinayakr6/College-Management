"""
Models for user roles, profile extensions, and security audit events.
"""

from django.db import models
from django.contrib.auth.models import User
from django.utils.translation import gettext_lazy as _


class Role(models.TextChoices):
    SUPER_ADMIN = 'SUPER_ADMIN', _('Super Administrator')
    PRINCIPAL = 'PRINCIPAL', _('Principal / Management')
    HOD = 'HOD', _('HOD / Department Coordinator')
    FACULTY = 'FACULTY', _('Faculty')
    EXAM_CELL = 'EXAM_CELL', _('Exam Cell')
    IQAC_NBA = 'IQAC_NBA', _('IQAC / NBA Coordinator')
    STUDENT = 'STUDENT', _('Student')
    AUDITOR = 'AUDITOR', _('Auditor / Read-only Reviewer')


class UserProfile(models.Model):
    """
    Extends standard Django user with institutional role and profile metadata.
    """
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='profile'
    )
    role = models.CharField(
        max_length=30,
        choices=Role.choices,
        default=Role.STUDENT,
        help_text=_('Primary institutional role defining default access.')
    )
    employee_or_usn = models.CharField(
        max_length=50,
        blank=True,
        db_index=True,
        help_text=_('Faculty Employee ID or Student USN.')
    )
    department_name = models.CharField(
        max_length=100,
        blank=True,
        help_text=_('Associated academic department or administrative unit.')
    )
    department = models.ForeignKey(
        'institution.Department',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='members',
        help_text=_('Linked institutional department.')
    )
    phone = models.CharField(
        max_length=20,
        blank=True
    )
    is_active_in_college = models.BooleanField(
        default=True,
        help_text=_('Whether this user currently holds an active college affiliation.')
    )
    granted_modules = models.JSONField(
        default=list,
        blank=True,
        help_text=_('Optional list of ERP module keys explicitly granted to this user by Admin.')
    )
    revoked_modules = models.JSONField(
        default=list,
        blank=True,
        help_text=_('Optional list of ERP module keys explicitly revoked from this user by Admin.')
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['user__username']
        verbose_name = _('User Profile')
        verbose_name_plural = _('User Profiles')

    def __str__(self):
        role_label = self.get_role_display()
        id_str = f" ({self.employee_or_usn})" if self.employee_or_usn else ""
        return f"{self.user.get_full_name() or self.user.username} - {role_label}{id_str}"

    @property
    def is_super_admin(self):
        return self.role == Role.SUPER_ADMIN or self.user.is_superuser

    @property
    def is_faculty_or_above(self):
        return self.role in [
            Role.SUPER_ADMIN,
            Role.PRINCIPAL,
            Role.HOD,
            Role.FACULTY,
            Role.IQAC_NBA,
            Role.EXAM_CELL
        ]


class RoleModuleAccess(models.Model):
    """
    Admin-configurable per-role visibility & access overrides for ERP modules.
    """
    role = models.CharField(
        max_length=30,
        choices=Role.choices,
        db_index=True
    )
    module_key = models.CharField(
        max_length=50,
        db_index=True
    )
    is_enabled = models.BooleanField(default=True)
    updated_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='updated_role_module_rules'
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('role', 'module_key')
        ordering = ['role', 'module_key']
        verbose_name = _('Role Module Access Policy')
        verbose_name_plural = _('Role Module Access Policies')

    def __str__(self):
        state = 'Enabled' if self.is_enabled else 'Disabled'
        return f"{self.get_role_display()} -> {self.module_key}: {state}"


class AuditEvent(models.Model):
    """
    Persistent, tamper-evident record of security and administrative operations.
    Hiding buttons in HTML is not security: sensitive actions write audit records here.
    """
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_events'
    )
    username_snapshot = models.CharField(
        max_length=150,
        blank=True,
        help_text=_('Preserved username in case the user record is later deleted.')
    )
    action = models.CharField(
        max_length=100,
        db_index=True,
        help_text=_('System action code (e.g., LOGIN, LOGOUT, ROLE_ASSIGNMENT, SCHEME_CHANGE).')
    )
    resource_type = models.CharField(
        max_length=100,
        blank=True,
        help_text=_('Target module or model name.')
    )
    resource_id = models.CharField(
        max_length=100,
        blank=True,
        help_text=_('Identifier of modified or accessed record.')
    )
    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True
    )
    details = models.TextField(
        blank=True,
        help_text=_('Human-readable description and parameters of the action.')
    )
    timestamp = models.DateTimeField(
        auto_now_add=True,
        db_index=True
    )

    class Meta:
        ordering = ['-timestamp']
        verbose_name = _('Audit Event')
        verbose_name_plural = _('Audit Events')

    @property
    def actor_name(self):
        if self.username_snapshot:
            return self.username_snapshot
        if self.user:
            return self.user.get_full_name() or self.user.username
        return 'System'

    def __str__(self):
        return f"[{self.timestamp.strftime('%Y-%m-%d %H:%M:%S')}] {self.actor_name} - {self.action}"

    @classmethod
    def log(cls, action, user=None, request=None, resource_type="", resource_id="", details=""):
        ip_addr = None
        username = ""
        if request:
            x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
            if x_forwarded_for:
                ip_addr = x_forwarded_for.split(',')[0].strip()
            else:
                ip_addr = request.META.get('REMOTE_ADDR')

            if not user and request.user.is_authenticated:
                user = request.user

        if user:
            username = getattr(user, 'username', '')

        return cls.objects.create(
            user=user if getattr(user, 'is_authenticated', False) else None,
            username_snapshot=username,
            action=action,
            resource_type=resource_type,
            resource_id=str(resource_id),
            ip_address=ip_addr,
            details=details
        )


def log_audit_event(action, user=None, request=None, model_name="", object_id="", object_repr="", details=""):
    """
    Standard helper to log security and administrative audit events across all apps.
    """
    resource_type = model_name or ""
    final_details = details or ""
    if object_repr:
        if final_details:
            final_details = f"{object_repr} - {final_details}"
        else:
            final_details = object_repr

    return AuditEvent.log(
        action=action,
        user=user,
        request=request,
        resource_type=resource_type,
        resource_id=object_id,
        details=final_details
    )

