"""
Server-side authorization decorators and mixins.
Official guideline: Hiding a button in HTML is not authorization.
All critical operations must be protected by server-side role and record-level checks.
"""

from functools import wraps
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.contrib.auth.mixins import AccessMixin
from .models import Role, AuditEvent


def has_role(user, *allowed_roles):
    """
    Check if a user is active and belongs to at least one of the specified roles.
    Superusers automatically pass.
    """
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True

    profile = getattr(user, 'profile', None)
    if not profile or not profile.is_active_in_college:
        return False

    return profile.role in allowed_roles


def role_required(*allowed_roles):
    """
    Decorator for views requiring one of the allowed roles.
    Logs an audit event if access is denied.
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect('accounts:login')

            if not has_role(request.user, *allowed_roles):
                AuditEvent.log(
                    action='PERMISSION_DENIED',
                    user=request.user,
                    request=request,
                    details=f"User attempted unauthorized access to '{request.path}'. Allowed roles: {allowed_roles}."
                )
                raise PermissionDenied("You do not have the required institutional role to access this resource.")

            return view_func(request, *args, **kwargs)
        return _wrapped_view
    return decorator


class RoleRequiredMixin(AccessMixin):
    """
    CBV mixin that enforces that the user has at least one of the required roles.
    """
    allowed_roles = ()

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()

        if not has_role(request.user, *self.allowed_roles):
            AuditEvent.log(
                action='PERMISSION_DENIED',
                user=request.user,
                request=request,
                details=f"User attempted unauthorized access to '{request.path}'. Allowed roles: {self.allowed_roles}."
            )
            raise PermissionDenied("You do not have the required institutional role to access this resource.")

        return super().dispatch(request, *args, **kwargs)
