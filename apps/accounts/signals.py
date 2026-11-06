"""
Signals for synchronizing user profiles, security groups, and audit logging.
"""

from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.models import User, Group
from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from .models import UserProfile, AuditEvent, Role


def sync_user_role_group(user, role):
    """
    Ensure the user is assigned the Django Group for their current Role
    and remove other role groups.
    """
    role_labels = {choice[1] for choice in Role.choices}
    current_label = dict(Role.choices).get(role, Role.STUDENT.label)

    # Ensure group exists
    target_group, _ = Group.objects.get_or_create(name=current_label)

    # Remove any existing role-specific groups that don't match
    for g in user.groups.all():
        if g.name in role_labels and g.name != current_label:
            user.groups.remove(g)

    if target_group not in user.groups.all():
        user.groups.add(target_group)


@receiver(post_save, sender=User)
def create_or_sync_user_profile(sender, instance, created, **kwargs):
    """
    Ensure each user has an associated UserProfile and is placed in the corresponding Group.
    """
    profile, _ = UserProfile.objects.get_or_create(user=instance)
    sync_user_role_group(instance, profile.role)


@receiver(post_save, sender=UserProfile)
def sync_profile_role_group(sender, instance, **kwargs):
    """
    Whenever UserProfile is saved or updated, keep the User's groups in sync.
    """
    sync_user_role_group(instance.user, instance.role)


@receiver(user_logged_in)
def log_successful_login(sender, request, user, **kwargs):
    AuditEvent.log(
        action='LOGIN_SUCCESS',
        user=user,
        request=request,
        details=f"User '{user.username}' logged in successfully."
    )


@receiver(user_logged_out)
def log_logout(sender, request, user, **kwargs):
    if user:
        AuditEvent.log(
            action='LOGOUT',
            user=user,
            request=request,
            details=f"User '{user.username}' logged out."
        )


@receiver(user_login_failed)
def log_failed_login(sender, credentials, request, **kwargs):
    username = credentials.get('username', 'UNKNOWN')
    AuditEvent.log(
        action='LOGIN_FAILED',
        user=None,
        request=request,
        details=f"Failed login attempt for username '{username}'."
    )
