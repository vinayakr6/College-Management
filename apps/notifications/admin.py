from django.contrib import admin
from .models import InAppNotification, Notice, RequestActionLog, ServiceRequest


@admin.register(Notice)
class NoticeAdmin(admin.ModelAdmin):
    list_display = ('reference_number', 'title', 'category', 'priority', 'audience_role', 'status', 'published_at')
    list_filter = ('status', 'category', 'priority', 'audience_role')
    search_fields = ('reference_number', 'title', 'body')


class RequestActionLogInline(admin.TabularInline):
    model = RequestActionLog
    extra = 0
    readonly_fields = ('actor', 'from_status', 'to_status', 'comments', 'created_at')


@admin.register(ServiceRequest)
class ServiceRequestAdmin(admin.ModelAdmin):
    list_display = ('request_code', 'request_type', 'subject', 'requester', 'department', 'status', 'created_at')
    list_filter = ('request_type', 'status', 'department')
    search_fields = ('request_code', 'subject', 'requester__username')
    inlines = [RequestActionLogInline]


@admin.register(InAppNotification)
class InAppNotificationAdmin(admin.ModelAdmin):
    list_display = ('recipient', 'notification_type', 'title', 'is_read', 'created_at')
    list_filter = ('notification_type', 'is_read')
    search_fields = ('recipient__username', 'title', 'message')
