from django.contrib import admin
from .models import (
    NBACycle, NBACriterion, NBASubCriterion,
    EvidenceReadinessItem, SARDraftSnapshot, SARPeerReview
)


class NBASubCriterionInline(admin.TabularInline):
    model = NBASubCriterion
    extra = 1


@admin.register(NBACriterion)
class NBACriterionAdmin(admin.ModelAdmin):
    list_display = ('criterion_number', 'title', 'tier', 'max_marks')
    list_filter = ('tier',)
    inlines = [NBASubCriterionInline]


@admin.register(NBASubCriterion)
class NBASubCriterionAdmin(admin.ModelAdmin):
    list_display = ('code', 'title', 'criterion', 'max_marks')
    list_filter = ('criterion__tier', 'criterion__criterion_number')


class EvidenceReadinessItemInline(admin.TabularInline):
    model = EvidenceReadinessItem
    extra = 0
    fields = ('sub_criterion', 'title', 'status', 'readiness_score', 'is_mandatory')


@admin.register(NBACycle)
class NBACycleAdmin(admin.ModelAdmin):
    list_display = ('name', 'program', 'tier', 'scheme', 'cay_academic_year', 'status')
    list_filter = ('tier', 'status', 'scheme__outcome_framework')
    search_fields = ('name', 'program__name', 'program__code')
    inlines = [EvidenceReadinessItemInline]


@admin.register(EvidenceReadinessItem)
class EvidenceReadinessItemAdmin(admin.ModelAdmin):
    list_display = ('title', 'cycle', 'sub_criterion', 'status', 'readiness_score', 'is_mandatory')
    list_filter = ('status', 'cycle__tier', 'is_mandatory')
    search_fields = ('title', 'notes')


class SARPeerReviewInline(admin.TabularInline):
    model = SARPeerReview
    extra = 0
    readonly_fields = ('reviewer', 'reviewer_role', 'action', 'comments', 'created_at')


@admin.register(SARDraftSnapshot)
class SARDraftSnapshotAdmin(admin.ModelAdmin):
    list_display = ('title', 'cycle', 'version', 'status', 'is_locked', 'created_by', 'created_at')
    list_filter = ('status', 'is_locked', 'criterion_type')
    search_fields = ('title',)
    inlines = [SARPeerReviewInline]


@admin.register(SARPeerReview)
class SARPeerReviewAdmin(admin.ModelAdmin):
    list_display = ('snapshot', 'reviewer', 'reviewer_role', 'action', 'created_at')
    list_filter = ('action', 'reviewer_role')
