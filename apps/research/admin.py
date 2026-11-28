from django.contrib import admin
from .models import (
    PatentRecord, ResearchGrantConsultancy, ResearchPublication,
    StudentProject, StudentProjectMember
)


@admin.register(ResearchPublication)
class ResearchPublicationAdmin(admin.ModelAdmin):
    list_display = ('title', 'publication_type', 'department', 'academic_year', 'lead_author', 'status')
    list_filter = ('publication_type', 'status', 'department', 'academic_year')
    search_fields = ('title', 'journal_or_conference_name', 'issn_isbn', 'doi_or_url')


@admin.register(ResearchGrantConsultancy)
class ResearchGrantConsultancyAdmin(admin.ModelAdmin):
    list_display = ('project_code', 'title', 'engagement_type', 'funding_agency', 'sanctioned_amount_inr', 'status')
    list_filter = ('engagement_type', 'status', 'department', 'academic_year')
    search_fields = ('project_code', 'title', 'funding_agency')


@admin.register(PatentRecord)
class PatentRecordAdmin(admin.ModelAdmin):
    list_display = ('application_number', 'title', 'department', 'filing_date', 'status')
    list_filter = ('status', 'department', 'academic_year')
    search_fields = ('application_number', 'title', 'inventors_list')


class StudentProjectMemberInline(admin.TabularInline):
    model = StudentProjectMember
    extra = 1


@admin.register(StudentProject)
class StudentProjectAdmin(admin.ModelAdmin):
    list_display = ('project_code', 'title', 'category', 'program', 'scheme', 'guide', 'status', 'evaluation_score')
    list_filter = ('category', 'status', 'scheme', 'program')
    search_fields = ('project_code', 'title', 'domain_area')
    inlines = [StudentProjectMemberInline]
