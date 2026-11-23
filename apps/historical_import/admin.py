from django.contrib import admin
from .models import (
    ImportBatch, ImportBatchRow, HistoricalProvenanceRecord, ManualHistoricalRecord
)


class ImportBatchRowInline(admin.TabularInline):
    model = ImportBatchRow
    extra = 0
    fields = ('row_number', 'status', 'is_duplicate', 'target_object_id', 'target_repr')
    readonly_fields = ('row_number', 'status', 'is_duplicate', 'target_object_id', 'target_repr')
    can_delete = False
    show_change_link = True


@admin.register(ImportBatch)
class ImportBatchAdmin(admin.ModelAdmin):
    list_display = (
        'batch_id', 'title', 'import_type', 'file_format', 'scheme',
        'status', 'total_rows', 'valid_rows', 'error_rows', 'duplicate_rows',
        'imported_rows', 'created_at'
    )
    list_filter = ('import_type', 'status', 'file_format', 'scheme')
    search_fields = ('batch_id', 'title', 'source_filename')
    readonly_fields = (
        'batch_id', 'source_filename', 'file_format', 'total_rows',
        'valid_rows', 'error_rows', 'duplicate_rows', 'imported_rows',
        'skipped_rows', 'created_at', 'validated_at', 'committed_at'
    )
    inlines = [ImportBatchRowInline]


@admin.register(ImportBatchRow)
class ImportBatchRowAdmin(admin.ModelAdmin):
    list_display = ('batch', 'row_number', 'status', 'is_duplicate', 'target_model', 'target_object_id')
    list_filter = ('status', 'is_duplicate', 'target_model')
    search_fields = ('batch__batch_id', 'target_object_id', 'target_repr')
    readonly_fields = ('batch', 'row_number', 'raw_data', 'parsed_data', 'errors', 'warnings')


@admin.register(HistoricalProvenanceRecord)
class HistoricalProvenanceRecordAdmin(admin.ModelAdmin):
    list_display = (
        'target_model', 'target_object_id', 'target_repr',
        'source_filename', 'source_row_number', 'imported_by', 'imported_at'
    )
    list_filter = ('target_model', 'imported_at')
    search_fields = ('target_object_id', 'target_repr', 'source_filename')
    readonly_fields = (
        'batch', 'target_model', 'target_object_id', 'target_repr',
        'source_filename', 'source_row_number', 'source_raw_data',
        'imported_by', 'imported_at'
    )


@admin.register(ManualHistoricalRecord)
class ManualHistoricalRecordAdmin(admin.ModelAdmin):
    list_display = ('entity_identifier', 'record_type', 'title', 'scheme', 'entered_by', 'is_verified', 'created_at')
    list_filter = ('record_type', 'is_verified', 'scheme')
    search_fields = ('entity_identifier', 'title', 'justification')
