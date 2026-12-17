"""
Admin configuration for curriculum and courses.
"""

from django.contrib import admin
from .models import Course, ProgramCurriculumCourse, MOOCElectiveOption, CourseOffering


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ('code', 'title', 'department', 'scheme', 'course_type', 'credits', 'is_common_course', 'is_active', 'is_withdrawn')
    list_filter = ('scheme', 'course_type', 'department', 'is_common_course', 'is_active', 'is_withdrawn')
    search_fields = ('code', 'title', 'vtu_stream_scope')


@admin.register(ProgramCurriculumCourse)
class ProgramCurriculumCourseAdmin(admin.ModelAdmin):
    list_display = ('program', 'scheme', 'semester_number', 'cycle', 'course', 'course_category', 'is_mandatory', 'has_published_syllabus')
    list_filter = ('scheme', 'program', 'semester_number', 'cycle', 'is_mandatory', 'has_published_syllabus')
    search_fields = ('course__code', 'course__title', 'program__code', 'elective_group')


@admin.register(MOOCElectiveOption)
class MOOCElectiveOptionAdmin(admin.ModelAdmin):
    list_display = ('program', 'scheme', 'semester_number', 'course_title', 'platform', 'duration_weeks', 'credits')
    list_filter = ('scheme', 'program', 'credits', 'platform')
    search_fields = ('course_title', 'sme_name')


@admin.register(CourseOffering)
class CourseOfferingAdmin(admin.ModelAdmin):
    list_display = ('course', 'academic_year', 'semester', 'section', 'is_active')
    list_filter = ('academic_year', 'semester', 'course__department')
    search_fields = ('course__code', 'course__title')
