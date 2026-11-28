"""
Server-side middleware enforcing Admin-configured module access boundaries.
If an administrator revokes a module for a role or user, direct URL navigation
is denied with HTTP 403 Forbidden and logged to AuditEvent.
"""

from django.core.exceptions import PermissionDenied
from apps.accounts.models import AuditEvent
from apps.accounts.module_access import resolve_module_for_path, user_has_module_access


class ModuleAccessMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path
        if (
            request.user.is_authenticated
            and not path.startswith('/static/')
            and not path.startswith('/media/')
            and not path.startswith('/admin/')
        ):
            module_key = resolve_module_for_path(path)
            if module_key and not user_has_module_access(request.user, module_key):
                AuditEvent.log(
                    action='PERMISSION_DENIED',
                    user=request.user,
                    request=request,
                    resource_type=f'Module:{module_key}',
                    details=f"Module '{module_key}' access denied by Admin access policy on '{path}'."
                )
                raise PermissionDenied(
                    f"Access to the '{module_key}' module has been restricted for your account by the Administrator."
                )

        return self.get_response(request)
