from django.contrib import admin
from .models import (
    PlacementApplication, PlacementDrive, RecruitingPartner,
    StudentInternship, TrainingProgram
)


@admin.register(RecruitingPartner)
class RecruitingPartnerAdmin(admin.ModelAdmin):
    list_display = ('name', 'industry_sector', 'partner_tier', 'hr_contact_email', 'is_active')
    list_filter = ('partner_tier', 'is_active')
    search_fields = ('name', 'industry_sector')


class PlacementApplicationInline(admin.TabularInline):
    model = PlacementApplication
    extra = 0


@admin.register(PlacementDrive)
class PlacementDriveAdmin(admin.ModelAdmin):
    list_display = ('drive_code', 'company', 'drive_type', 'job_role', 'package_lpa', 'min_cgpa_cutoff', 'drive_date', 'status')
    list_filter = ('drive_type', 'status', 'academic_year')
    search_fields = ('drive_code', 'company__name', 'job_role')
    inlines = [PlacementApplicationInline]


@admin.register(StudentInternship)
class StudentInternshipAdmin(admin.ModelAdmin):
    list_display = ('student', 'organization_name', 'domain', 'academic_year', 'duration_weeks', 'status', 'evaluation_score')
    list_filter = ('status', 'academic_year')
    search_fields = ('student__usn', 'organization_name', 'domain')


@admin.register(TrainingProgram)
class TrainingProgramAdmin(admin.ModelAdmin):
    list_display = ('title', 'focus_area', 'academic_year', 'department', 'participants_count', 'status')
    list_filter = ('status', 'academic_year', 'department')
