"""
Admin site registrations for institutional models and VTU regulation schemes.
"""

from django.contrib import admin
from .models import (
    Institution, Department, Program, AcademicYear,
    AcademicRegulationScheme, Cohort, Semester, Section
)


@admin.register(Institution)
class InstitutionAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'university_affiliation', 'city', 'established_year')
    search_fields = ('name', 'code', 'university_affiliation')


class ProgramInline(admin.TabularInline):
    model = Program
    extra = 0
    fields = ('code', 'name', 'degree_level', 'is_active')


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'department_type', 'is_active', 'established_year')
    list_filter = ('department_type', 'is_active')
    search_fields = ('code', 'name')
    inlines = [ProgramInline]


class SemesterInline(admin.TabularInline):
    model = Semester
    extra = 0
    fields = ('number', 'name', 'term')


@admin.register(Program)
class ProgramAdmin(admin.ModelAdmin):
    list_display = ('code', 'vtu_branch_code', 'name', 'department', 'vtu_stream', 'degree_level', 'is_active')
    list_filter = ('degree_level', 'department', 'vtu_stream', 'is_active')
    search_fields = ('code', 'vtu_branch_code', 'name', 'official_vtu_name')
    inlines = [SemesterInline]


@admin.register(AcademicYear)
class AcademicYearAdmin(admin.ModelAdmin):
    list_display = ('name', 'start_date', 'end_date', 'is_current')
    list_filter = ('is_current',)
    search_fields = ('name',)


@admin.register(AcademicRegulationScheme)
class AcademicRegulationSchemeAdmin(admin.ModelAdmin):
    list_display = (
        'name', 'scheme_year', 'outcome_framework', 'total_credits_required',
        'verification_status', 'verified_by', 'verification_date', 'is_active_for_admissions'
    )
    list_filter = ('outcome_framework', 'verification_status', 'is_active_for_admissions', 'scheme_year')
    search_fields = ('name', 'source_document_title', 'source_document_ref_no', 'issuing_authority')
    fieldsets = (
        ('Scheme Core Specification', {
            'fields': (
                'name', 'scheme_year', 'outcome_framework', 'total_credits_required',
                'min_passing_cgpa', 'credit_framework', 'additional_skill_labs_required',
                'aicte_activity_points_regular', 'requires_ipcc_split_cie_pass',
                'grading_system_summary', 'is_active_for_admissions'
            )
        }),
        ('Official Source Verification (NBA/VTU Compliance)', {
            'fields': (
                'source_document_title', 'source_document_ref_no', 'issuing_authority',
                'verification_status', 'verified_by', 'verification_date', 'verification_remarks'
            )
        }),
    )


class SectionInline(admin.TabularInline):
    model = Section
    extra = 0
    fields = ('name', 'semester', 'academic_year', 'max_capacity', 'room_number')


@admin.register(Cohort)
class CohortAdmin(admin.ModelAdmin):
    list_display = (
        'name', 'program', 'admission_academic_year', 'regulation_scheme',
        'get_outcome_framework', 'expected_graduation_year', 'is_active'
    )
    list_filter = ('regulation_scheme__outcome_framework', 'admission_academic_year', 'program', 'is_active')
    search_fields = ('name', 'program__code')
    inlines = [SectionInline]

    def get_outcome_framework(self, obj):
        return obj.regulation_scheme.get_outcome_framework_display()
    get_outcome_framework.short_description = 'Outcome Framework'


@admin.register(Semester)
class SemesterAdmin(admin.ModelAdmin):
    list_display = ('program', 'number', 'name', 'term')
    list_filter = ('term', 'program')
    search_fields = ('program__code', 'name')


@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):
    list_display = ('cohort', 'name', 'semester', 'academic_year', 'max_capacity', 'room_number')
    list_filter = ('academic_year', 'semester__term')
    search_fields = ('cohort__name', 'name', 'room_number')
