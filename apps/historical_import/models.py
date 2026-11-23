import uuid
from django.db import models
from django.conf import settings
from django.utils import timezone
from django.urls import reverse
from django.utils.translation import gettext_lazy as _


class ImportType(models.TextChoices):
    STUDENTS = 'STUDENTS', _('Historical Students & Admissions')
    COURSES = 'COURSES', _('Historical Course Catalog')
    CO_PO_MAPPINGS = 'CO_PO_MAPPINGS', _('Historical CO Definitions & CO-PO Mappings (11-PO/12-PO)')
    EXAM_RESULTS = 'EXAM_RESULTS', _('Historical Assessment Marks & SEE Results')
    FACULTY_ASSIGNMENTS = 'FACULTY_ASSIGNMENTS', _('Historical Faculty Course Assignments')


class ImportBatchStatus(models.TextChoices):
    PENDING = 'PENDING', _('Pending Mapping')
    MAPPED = 'MAPPED', _('Mapped & Ready for Preview')
    VALIDATED = 'VALIDATED', _('Validated (Dry Run Complete)')
    COMMITTED = 'COMMITTED', _('Fully Committed')
    PARTIALLY_COMMITTED = 'PARTIALLY_COMMITTED', _('Partially Committed (Errors/Duplicates Skipped)')
    FAILED = 'FAILED', _('Failed')
    CANCELLED = 'CANCELLED', _('Cancelled')


class RowStatus(models.TextChoices):
    PENDING = 'PENDING', _('Pending')
    VALID = 'VALID', _('Valid')
    ERROR = 'ERROR', _('Validation Error')
    DUPLICATE = 'DUPLICATE', _('Duplicate Detected')
    WARNING = 'WARNING', _('Warning')
    COMMITTED = 'COMMITTED', _('Committed to Database')
    SKIPPED = 'SKIPPED', _('Skipped')


class ImportBatch(models.Model):
    """
    Tracks an uploaded historical spreadsheet or CSV file through mapping,
    dry-run validation, duplicate detection, and final safe commit.
    """
    batch_id = models.CharField(
        max_length=64,
        unique=True,
        db_index=True,
        help_text=_("Unique migration batch tracking identifier")
    )
    title = models.CharField(max_length=255, help_text=_("Human-readable label for this migration batch"))
    import_type = models.CharField(max_length=32, choices=ImportType.choices)
    source_filename = models.CharField(max_length=255)
    file_format = models.CharField(max_length=10, choices=[('csv', 'CSV'), ('xlsx', 'Excel (XLSX)')])
    uploaded_file = models.FileField(upload_to='historical_imports/%Y/%m/')
    
    status = models.CharField(
        max_length=32,
        choices=ImportBatchStatus.choices,
        default=ImportBatchStatus.PENDING
    )

    scheme = models.ForeignKey(
        'institution.AcademicRegulationScheme',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='historical_import_batches',
        help_text=_("Associated VTU scheme for framework validation (11-PO vs 12-PO)")
    )
    program = models.ForeignKey(
        'institution.Program',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='historical_import_batches'
    )
    academic_year = models.ForeignKey(
        'institution.AcademicYear',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='historical_import_batches'
    )

    mapping_config = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Column mapping configuration {source_col: target_field}")
    )

    total_rows = models.PositiveIntegerField(default=0)
    valid_rows = models.PositiveIntegerField(default=0)
    error_rows = models.PositiveIntegerField(default=0)
    duplicate_rows = models.PositiveIntegerField(default=0)
    imported_rows = models.PositiveIntegerField(default=0)
    skipped_rows = models.PositiveIntegerField(default=0)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='created_import_batches'
    )
    committed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='committed_import_batches'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    validated_at = models.DateTimeField(null=True, blank=True)
    committed_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    summary_log = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = _('Import Batch')
        verbose_name_plural = _('Import Batches')

    def __str__(self):
        return f"[{self.batch_id}] {self.title} ({self.get_import_type_display()}) - {self.get_status_display()}"

    def save(self, *args, **kwargs):
        if not self.batch_id:
            now_str = timezone.now().strftime('%Y%m%d')
            uid_short = uuid.uuid4().hex[:6].upper()
            self.batch_id = f"BATCH-{now_str}-{uid_short}"
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('historical_import:batch_detail', kwargs={'pk': self.pk})

    @property
    def po_framework_label(self):
        if self.scheme:
            from apps.institution.models import OutcomeFrameworkType
            if self.scheme.outcome_framework == OutcomeFrameworkType.FRAMEWORK_11_PO:
                return "11-PO Framework (2025+ Scheme)"
            return "12-PO Framework (Pre-2025 Scheme)"
        return "Not scheme-specific"


class ImportBatchRow(models.Model):
    """
    Stores an individual row extracted from an import spreadsheet,
    preserving exact original raw inputs and recording row-level validation errors.
    """
    batch = models.ForeignKey(
        ImportBatch,
        on_delete=models.CASCADE,
        related_name='rows'
    )
    row_number = models.PositiveIntegerField(db_index=True)
    raw_data = models.JSONField(
        default=dict,
        help_text=_("Original verbatim source data from CSV/Excel row")
    )
    parsed_data = models.JSONField(
        default=dict,
        help_text=_("Transformed/mapped data mapped to target system attributes")
    )
    status = models.CharField(
        max_length=20,
        choices=RowStatus.choices,
        default=RowStatus.PENDING
    )
    errors = models.JSONField(
        default=list,
        blank=True,
        help_text=_("List of error dictionaries [{'field': '...', 'message': '...'}]")
    )
    warnings = models.JSONField(
        default=list,
        blank=True,
        help_text=_("List of non-blocking warning messages")
    )
    is_duplicate = models.BooleanField(default=False)
    duplicate_reason = models.CharField(max_length=255, blank=True)
    target_model = models.CharField(max_length=100, blank=True)
    target_object_id = models.CharField(max_length=255, blank=True)
    target_repr = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['batch', 'row_number']
        unique_together = ('batch', 'row_number')
        verbose_name = _('Import Batch Row')
        verbose_name_plural = _('Import Batch Rows')

    def __str__(self):
        return f"Batch {self.batch.batch_id} - Row {self.row_number}: {self.get_status_display()}"


class HistoricalProvenanceRecord(models.Model):
    """
    Non-destructive provenance record preserving source file, row number,
    raw input payload, and importing user for every successfully created record.
    """
    batch = models.ForeignKey(
        ImportBatch,
        on_delete=models.CASCADE,
        related_name='provenance_records'
    )
    target_model = models.CharField(max_length=100, db_index=True)
    target_object_id = models.CharField(max_length=255, db_index=True)
    target_repr = models.CharField(max_length=255)
    source_filename = models.CharField(max_length=255)
    source_row_number = models.PositiveIntegerField()
    source_raw_data = models.JSONField(
        default=dict,
        help_text=_("Snapshot of verbatim source data at migration time")
    )
    imported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True
    )
    imported_at = models.DateTimeField(default=timezone.now)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-imported_at']
        verbose_name = _('Historical Provenance Record')
        verbose_name_plural = _('Historical Provenance Records')

    def __str__(self):
        return f"Provenance [{self.target_model}:{self.target_object_id}] via {self.source_filename} (Row {self.source_row_number})"


class ManualHistoricalRecord(models.Model):
    """
    Authorized manual entry interface for exceptional historical records
    (e.g., individual missing records, legacy exemptions) with institutional justification.
    """
    record_type = models.CharField(max_length=50, choices=ImportType.choices)
    entity_identifier = models.CharField(
        max_length=100,
        help_text=_("USN, Course Code, or other primary institutional identifier")
    )
    title = models.CharField(max_length=255)
    scheme = models.ForeignKey(
        'institution.AcademicRegulationScheme',
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    academic_year = models.ForeignKey(
        'institution.AcademicYear',
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    payload = models.JSONField(
        default=dict,
        help_text=_("Structured JSON attributes of the historical entry")
    )
    justification = models.TextField(
        help_text=_("Institutional reason why this record was entered manually rather than batch imported")
    )
    entered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='entered_manual_records'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    is_verified = models.BooleanField(default=False)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='verified_manual_records'
    )
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = _('Manual Historical Record')
        verbose_name_plural = _('Manual Historical Records')

    def __str__(self):
        return f"Manual {self.get_record_type_display()} - {self.entity_identifier} ({'Verified' if self.is_verified else 'Pending Verification'})"
