from django.contrib import admin
from .models import AssessmentSchemePolicy, AssessmentComponent, StudentAssessmentMark, CourseCIEConsolidation


@admin.register(AssessmentSchemePolicy)
class AssessmentSchemePolicyAdmin(admin.ModelAdmin):
    list_display = ('name', 'scheme', 'effective_from', 'max_cie_marks', 'min_cie_passing_marks', 'test_aggregation_rule', 'is_active', 'version')
    list_filter = ('is_active', 'test_aggregation_rule', 'scheme')
    search_fields = ('name',)


class StudentAssessmentMarkInline(admin.TabularInline):
    model = StudentAssessmentMark
    extra = 0
    fields = ('student', 'marks_obtained', 'is_absent', 'remarks')


@admin.register(AssessmentComponent)
class AssessmentComponentAdmin(admin.ModelAdmin):
    list_display = ('course_offering', 'name', 'component_type', 'max_marks', 'weightage', 'conducted_date', 'is_locked')
    list_filter = ('component_type', 'is_locked', 'conducted_date')
    search_fields = ('name', 'course_offering__course__code', 'course_offering__course__title')
    inlines = [StudentAssessmentMarkInline]


@admin.register(StudentAssessmentMark)
class StudentAssessmentMarkAdmin(admin.ModelAdmin):
    list_display = ('assessment_component', 'student', 'marks_obtained', 'is_absent', 'entered_by')
    list_filter = ('is_absent', 'assessment_component__component_type')
    search_fields = ('student__usn', 'student__user__first_name', 'assessment_component__name')


@admin.register(CourseCIEConsolidation)
class CourseCIEConsolidationAdmin(admin.ModelAdmin):
    list_display = ('course_offering', 'student', 'tests_scaled_mark', 'aat_scaled_mark', 'total_cie_mark', 'is_eligible_for_see', 'status')
    list_filter = ('status', 'is_eligible_for_see')
    search_fields = ('student__usn', 'student__user__first_name', 'course_offering__course__code')
