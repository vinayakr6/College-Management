"""
Admin site registrations for Accounts and Audit models.
"""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User
from .models import UserProfile, AuditEvent, RoleModuleAccess


class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False
    verbose_name_plural = 'College Profile & Role'
    fields = ('role', 'employee_or_usn', 'department_name', 'phone', 'is_active_in_college')


class CustomUserAdmin(BaseUserAdmin):
    inlines = (UserProfileInline,)
    list_display = ('username', 'email', 'first_name', 'last_name', 'get_role', 'is_staff')
    list_filter = ('profile__role', 'is_staff', 'is_superuser', 'is_active')

    def get_role(self, obj):
        if hasattr(obj, 'profile'):
            return obj.profile.get_role_display()
        return '-'
    get_role.short_description = 'Institutional Role'


# Re-register UserAdmin with the profile inline
admin.site.unregister(User)
admin.site.register(User, CustomUserAdmin)


@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ('timestamp', 'action', 'user', 'username_snapshot', 'ip_address', 'resource_type')
    list_filter = ('action', 'timestamp', 'resource_type')
    search_fields = ('username_snapshot', 'action', 'details', 'resource_id', 'ip_address')
    readonly_fields = ('user', 'username_snapshot', 'action', 'resource_type', 'resource_id', 'ip_address', 'details', 'timestamp')

    def has_add_permission(self, request):
        return False  # Audit records cannot be manually forged via admin

    def has_change_permission(self, request, obj=None):
        return False  # Audit records are immutable

    def has_delete_permission(self, request, obj=None):
        return False  # Audit records cannot be deleted via admin


@admin.register(RoleModuleAccess)
class RoleModuleAccessAdmin(admin.ModelAdmin):
    list_display = ('role', 'module_key', 'is_enabled', 'updated_by', 'updated_at')
    list_filter = ('role', 'is_enabled')
