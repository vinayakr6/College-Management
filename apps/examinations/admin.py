from django.contrib import admin
from .models import ExaminationSession, GradingPolicy, CourseExamResult, ResultRevisionLog


@admin.register(ExaminationSession)
class ExaminationSessionAdmin(admin.ModelAdmin):
    list_display = ('name', 'session_code', 'academic_year', 'exam_type', 'start_date', 'end_date', 'is_active', 'is_results_published')
    list_filter = ('exam_type', 'is_active', 'is_results_published', 'academic_year')
    search_fields = ('name', 'session_code')


@admin.register(GradingPolicy)
class GradingPolicyAdmin(admin.ModelAdmin):
    list_display = ('name', 'scheme', 'effective_from', 'min_see_passing_percentage', 'min_total_passing_percentage', 'is_active', 'version')
    list_filter = ('is_active', 'scheme')
    search_fields = ('name',)


@admin.register(CourseExamResult)
class CourseExamResultAdmin(admin.ModelAdmin):
    list_display = ('student', 'course_offering', 'examination', 'cie_marks', 'see_scaled_marks', 'total_marks', 'letter_grade', 'grade_point', 'result_status', 'status', 'version', 'is_latest')
    list_filter = ('status', 'result_status', 'letter_grade', 'is_latest', 'examination')
    search_fields = ('student__usn', 'student__user__first_name', 'course_offering__course__code')


@admin.register(ResultRevisionLog)
class ResultRevisionLogAdmin(admin.ModelAdmin):
    list_display = ('result', 'previous_version', 'new_version', 'old_total_marks', 'new_total_marks', 'old_grade', 'new_grade', 'authorized_by', 'timestamp')
    list_filter = ('timestamp',)
    search_fields = ('result__student__usn', 'reason', 'authorized_by__username')
