from django.contrib import admin
from .models import (
    ProgramEducationalObjective, ProgramSpecificOutcome, ProgramOutcome,
    CourseOutcome, COPOMapping, OBEAttainmentPolicy, AssessmentCOTarget,
    CourseAttainmentRun, NBAEvidenceRecord
)


@admin.register(ProgramEducationalObjective)
class PEOAdmin(admin.ModelAdmin):
    list_display = ('code', 'program', 'title', 'order', 'is_active')
    list_filter = ('program', 'is_active')
    search_fields = ('code', 'title', 'description')


@admin.register(ProgramSpecificOutcome)
class PSOAdmin(admin.ModelAdmin):
    list_display = ('code', 'program', 'title', 'order', 'is_active')
    list_filter = ('program', 'is_active')
    search_fields = ('code', 'title', 'description')


@admin.register(ProgramOutcome)
class ProgramOutcomeAdmin(admin.ModelAdmin):
    list_display = ('code', 'number', 'framework_type', 'scheme', 'title')
    list_filter = ('framework_type', 'scheme')
    search_fields = ('code', 'title', 'description')


@admin.register(CourseOutcome)
class CourseOutcomeAdmin(admin.ModelAdmin):
    list_display = ('code', 'course', 'bloom_level', 'target_percentage', 'target_level', 'is_active')
    list_filter = ('course__department', 'bloom_level', 'is_active')
    search_fields = ('code', 'statement', 'course__code', 'course__title')


@admin.register(COPOMapping)
class COPOMappingAdmin(admin.ModelAdmin):
    list_display = ('course_outcome', 'program_outcome', 'program_specific_outcome', 'correlation_level')
    list_filter = ('correlation_level', 'course_outcome__course')
    search_fields = ('course_outcome__code', 'justification')


@admin.register(OBEAttainmentPolicy)
class OBEAttainmentPolicyAdmin(admin.ModelAdmin):
    list_display = ('name', 'scheme', 'version', 'direct_weight', 'indirect_weight', 'is_active')
    list_filter = ('scheme', 'is_active')


@admin.register(AssessmentCOTarget)
class AssessmentCOTargetAdmin(admin.ModelAdmin):
    list_display = ('assessment_component', 'course_outcome', 'max_marks_allocated')
    list_filter = ('assessment_component__course_offering__course',)


@admin.register(CourseAttainmentRun)
class CourseAttainmentRunAdmin(admin.ModelAdmin):
    list_display = ('course_offering', 'version', 'status', 'is_latest', 'calculated_by', 'calculated_at', 'approved_by')
    list_filter = ('status', 'is_latest', 'course_offering__semester')
    search_fields = ('course_offering__course__code', 'course_offering__course__title')


@admin.register(NBAEvidenceRecord)
class NBAEvidenceRecordAdmin(admin.ModelAdmin):
    list_display = ('title', 'criterion_number', 'program', 'scheme', 'owner', 'reviewer', 'status', 'updated_at')
    list_filter = ('criterion_number', 'program', 'scheme', 'status')
    search_fields = ('title', 'description', 'criterion_number')
