"""
Admin configuration for curriculum and courses.
"""

from django.contrib import admin
from .models import Course, CourseOffering


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ('code', 'title', 'department', 'scheme', 'course_type', 'credits', 'is_active')
    list_filter = ('scheme', 'course_type', 'department', 'is_active')
    search_fields = ('code', 'title')


@admin.register(CourseOffering)
class CourseOfferingAdmin(admin.ModelAdmin):
    list_display = ('course', 'academic_year', 'semester', 'section', 'is_active')
    list_filter = ('academic_year', 'semester', 'course__department')
    search_fields = ('course__code', 'course__title')
