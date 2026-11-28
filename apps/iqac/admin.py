from django.contrib import admin
from .models import (
    Committee, CommitteeMember, CommitteeMeeting, MeetingActionItem,
    AcademicEvent, EventParticipation, QualityInitiative, IQACAnnualReport
)


class CommitteeMemberInline(admin.TabularInline):
    model = CommitteeMember
    extra = 1


@admin.register(Committee)
class CommitteeAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'committee_type', 'department', 'academic_year', 'is_active')
    list_filter = ('committee_type', 'academic_year', 'is_active')
    search_fields = ('code', 'name')
    inlines = [CommitteeMemberInline]


class MeetingActionItemInline(admin.TabularInline):
    model = MeetingActionItem
    extra = 1


@admin.register(CommitteeMeeting)
class CommitteeMeetingAdmin(admin.ModelAdmin):
    list_display = ('meeting_number', 'title', 'committee', 'meeting_date', 'status')
    list_filter = ('status', 'committee__committee_type')
    search_fields = ('meeting_number', 'title')
    inlines = [MeetingActionItemInline]


@admin.register(MeetingActionItem)
class MeetingActionItemAdmin(admin.ModelAdmin):
    list_display = ('meeting', 'assigned_to', 'target_date', 'status')
    list_filter = ('status', 'target_date')


class EventParticipationInline(admin.TabularInline):
    model = EventParticipation
    extra = 0


@admin.register(AcademicEvent)
class AcademicEventAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'academic_year', 'organizing_department', 'start_date', 'status')
    list_filter = ('category', 'status', 'academic_year')
    search_fields = ('title', 'resource_person')
    inlines = [EventParticipationInline]


@admin.register(QualityInitiative)
class QualityInitiativeAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'academic_year', 'department', 'status', 'lead_owner')
    list_filter = ('category', 'status', 'academic_year')
    search_fields = ('title', 'problem_statement')


@admin.register(IQACAnnualReport)
class IQACAnnualReportAdmin(admin.ModelAdmin):
    list_display = ('title', 'academic_year', 'version', 'status', 'is_locked', 'created_by', 'created_at')
    list_filter = ('status', 'is_locked', 'academic_year')
