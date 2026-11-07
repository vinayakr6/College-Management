from django.contrib import admin
from .models import AttendancePolicy, ClassSession, AttendanceRecord, AttendanceCorrectionRequest


@admin.register(AttendancePolicy)
class AttendancePolicyAdmin(admin.ModelAdmin):
    list_display = ('name', 'scheme', 'effective_from', 'minimum_percentage_required', 'condonation_percentage_allowed', 'count_od_as_present', 'is_active')
    list_filter = ('is_active', 'scheme')
    search_fields = ('name',)


class AttendanceRecordInline(admin.TabularInline):
    model = AttendanceRecord
    extra = 0
    fields = ('student', 'status', 'remarks')


@admin.register(ClassSession)
class ClassSessionAdmin(admin.ModelAdmin):
    list_display = ('course_offering', 'section', 'faculty', 'session_date', 'session_type', 'hours_conducted', 'status', 'attendance_taken')
    list_filter = ('status', 'session_type', 'attendance_taken', 'session_date')
    search_fields = ('course_offering__course__code', 'course_offering__course__title', 'faculty__user__first_name', 'topic_covered')
    inlines = [AttendanceRecordInline]


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = ('session', 'student', 'status', 'recorded_by', 'created_at')
    list_filter = ('status', 'session__session_date')
    search_fields = ('student__usn', 'student__user__first_name', 'session__course_offering__course__code')


@admin.register(AttendanceCorrectionRequest)
class AttendanceCorrectionRequestAdmin(admin.ModelAdmin):
    list_display = ('attendance_record', 'original_status', 'proposed_status', 'requested_by', 'status', 'reviewed_by', 'created_at')
    list_filter = ('status', 'proposed_status')
    search_fields = ('attendance_record__student__usn', 'reason', 'review_notes')
