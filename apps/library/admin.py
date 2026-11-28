from django.contrib import admin
from .models import (
    AssetItem, AssetMaintenanceLog, BookCirculation,
    LabUtilizationLog, Laboratory, LibraryResource
)


@admin.register(LibraryResource)
class LibraryResourceAdmin(admin.ModelAdmin):
    list_display = ('accession_number', 'title', 'category', 'department', 'available_copies', 'total_copies')
    list_filter = ('category', 'department', 'is_active')
    search_fields = ('accession_number', 'title', 'authors', 'isbn_issn')


@admin.register(BookCirculation)
class BookCirculationAdmin(admin.ModelAdmin):
    list_display = ('resource', 'borrower', 'issue_date', 'due_date', 'return_date', 'status')
    list_filter = ('status', 'issue_date')
    search_fields = ('resource__accession_number', 'borrower__username')


@admin.register(Laboratory)
class LaboratoryAdmin(admin.ModelAdmin):
    list_display = ('lab_code', 'name', 'department', 'room_number', 'seating_capacity', 'safety_compliance_status')
    list_filter = ('department', 'safety_compliance_status', 'is_active')


@admin.register(AssetItem)
class AssetItemAdmin(admin.ModelAdmin):
    list_display = ('asset_tag', 'name', 'category', 'laboratory', 'department', 'condition', 'purchase_cost_inr', 'quantity')
    list_filter = ('category', 'condition', 'department')
    search_fields = ('asset_tag', 'name', 'serial_number')


@admin.register(AssetMaintenanceLog)
class AssetMaintenanceLogAdmin(admin.ModelAdmin):
    list_display = ('asset', 'maintenance_type', 'reported_date', 'completed_date', 'status', 'cost_inr')
    list_filter = ('maintenance_type', 'status')


@admin.register(LabUtilizationLog)
class LabUtilizationLogAdmin(admin.ModelAdmin):
    list_display = ('laboratory', 'session_date', 'hours_used', 'student_count', 'safety_briefing_confirmed')
    list_filter = ('laboratory', 'session_date')
