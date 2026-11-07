"""
Admin site registrations for Faculty records.
"""

from django.contrib import admin
from .models import FacultyProfile, FacultyCourseAssignment


class FacultyCourseAssignmentInline(admin.TabularInline):
    model = FacultyCourseAssignment
    extra = 0
    fields = ('course_offering', 'role', 'weekly_hours', 'is_approved_by_hod')


@admin.register(FacultyProfile)
class FacultyProfileAdmin(admin.ModelAdmin):
    list_display = ('employee_id', 'full_name', 'department', 'designation', 'is_hod', 'is_active')
    list_filter = ('department', 'designation', 'is_hod', 'is_active')
    search_fields = ('employee_id', 'user__first_name', 'user__last_name', 'user__username')
    inlines = [FacultyCourseAssignmentInline]


@admin.register(FacultyCourseAssignment)
class FacultyCourseAssignmentAdmin(admin.ModelAdmin):
    list_display = ('faculty', 'course_offering', 'role', 'weekly_hours', 'is_approved_by_hod')
    list_filter = ('role', 'is_approved_by_hod', 'course_offering__academic_year')
    search_fields = ('faculty__employee_id', 'faculty__user__first_name', 'course_offering__course__code')
