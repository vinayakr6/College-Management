"""
Admin site registrations for Student records.
"""

from django.contrib import admin
from .models import StudentProfile, StudentCourseEnrollment


class StudentCourseEnrollmentInline(admin.TabularInline):
    model = StudentCourseEnrollment
    extra = 0
    fields = ('course_offering', 'enrollment_type', 'is_active')


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = (
        'usn', 'full_name', 'program', 'cohort', 'get_scheme',
        'get_po_count', 'current_section', 'enrollment_status'
    )
    list_filter = ('cohort__regulation_scheme__outcome_framework', 'program', 'cohort', 'enrollment_status')
    search_fields = ('usn', 'user__first_name', 'user__last_name', 'user__username')
    inlines = [StudentCourseEnrollmentInline]

    def get_scheme(self, obj):
        return obj.regulation_scheme.name
    get_scheme.short_description = 'Governing Scheme'

    def get_po_count(self, obj):
        return f"{obj.po_count} POs"
    get_po_count.short_description = 'Framework'


@admin.register(StudentCourseEnrollment)
class StudentCourseEnrollmentAdmin(admin.ModelAdmin):
    list_display = ('student', 'course_offering', 'enrollment_type', 'is_active', 'enrolled_date')
    list_filter = ('enrollment_type', 'is_active', 'course_offering__academic_year')
    search_fields = ('student__usn', 'course_offering__course__code')
