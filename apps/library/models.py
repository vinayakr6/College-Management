"""
Models for Phase 9 Module 4: Library, Laboratories & Asset Inventory.
Covers Library Resources & Book Circulation (atomic availability updates),
Laboratories with safety compliance tracking, Lab Equipment / Assets,
Maintenance/Calibration logs, Lab Utilization, and NBA Criterion 6 Evidence Linkage.
"""

from decimal import Decimal
from django.db import models, transaction
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.institution.models import Department
from apps.obe.models import NBAEvidenceRecord


class ResourceCategory(models.TextChoices):
    TEXTBOOK = 'TEXTBOOK', _('Course Textbook')
    REFERENCE_BOOK = 'REFERENCE_BOOK', _('Reference Book / Handbook')
    JOURNAL = 'JOURNAL', _('Print / Bound Journal')
    E_RESOURCE = 'E_RESOURCE', _('E-Book / Digital Database')
    THESIS = 'THESIS', _('Project Report / Thesis')


class LibraryResource(models.Model):
    """
    Catalogued book, journal, or learning resource in Central or Department Library.
    """
    accession_number = models.CharField(max_length=50, unique=True)
    title = models.CharField(max_length=255)
    authors = models.CharField(max_length=255)
    publisher = models.CharField(max_length=150, blank=True)
    isbn_issn = models.CharField(max_length=50, blank=True)
    category = models.CharField(
        max_length=20,
        choices=ResourceCategory.choices,
        default=ResourceCategory.TEXTBOOK
    )
    department = models.ForeignKey(
        Department,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='library_resources',
        help_text=_("Leave blank for General Central Library holdings.")
    )
    shelf_location = models.CharField(max_length=80, default="Central Rack A-01")
    total_copies = models.PositiveIntegerField(default=1)
    available_copies = models.PositiveIntegerField(default=1)
    unit_cost_inr = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['accession_number', 'title']
        verbose_name = _("Library Resource")
        verbose_name_plural = _("Library Resources")

    def clean(self):
        super().clean()
        if self.total_copies < 1:
            raise ValidationError({'total_copies': _("Total copies must be at least 1.")})
        if self.available_copies > self.total_copies:
            raise ValidationError({'available_copies': _("Available copies cannot exceed total copies.")})
        if self.unit_cost_inr < 0:
            raise ValidationError({'unit_cost_inr': _("Unit cost cannot be negative.")})

    def __str__(self):
        return f"[{self.accession_number}] {self.title} ({self.available_copies}/{self.total_copies} avail)"


class CirculationStatus(models.TextChoices):
    ISSUED = 'ISSUED', _('Issued')
    RETURNED = 'RETURNED', _('Returned')
    LOST = 'LOST', _('Lost / Damaged')


class BookCirculation(models.Model):
    """
    Tracks individual issue/return transactions with atomic stock updates.
    """
    resource = models.ForeignKey(
        LibraryResource,
        on_delete=models.PROTECT,
        related_name='circulations'
    )
    borrower = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='library_loans'
    )
    issue_date = models.DateField(default=timezone.localdate)
    due_date = models.DateField()
    return_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=15,
        choices=CirculationStatus.choices,
        default=CirculationStatus.ISSUED
    )
    fine_inr = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))
    issued_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='issued_books'
    )
    remarks = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['-issue_date', '-id']
        verbose_name = _("Book Circulation Record")
        verbose_name_plural = _("Book Circulation Records")

    def clean(self):
        super().clean()
        if self.issue_date and self.due_date and self.due_date < self.issue_date:
            raise ValidationError({'due_date': _("Due date cannot precede issue date.")})
        if self.return_date and self.issue_date and self.return_date < self.issue_date:
            raise ValidationError({'return_date': _("Return date cannot precede issue date.")})
        if not self.pk and self.status == CirculationStatus.ISSUED:
            if self.resource_id and self.resource.available_copies < 1:
                raise ValidationError({'resource': _("No copies currently available to issue.")})

    @property
    def is_overdue(self):
        return self.status == CirculationStatus.ISSUED and self.due_date < timezone.localdate()

    @classmethod
    @transaction.atomic
    def issue_book(cls, resource, borrower, due_date, issued_by, remarks=""):
        locked_res = LibraryResource.objects.select_for_update().get(pk=resource.pk)
        if locked_res.available_copies < 1:
            raise ValidationError(_("No copies available for this library resource."))
        loan = cls(
            resource=locked_res,
            borrower=borrower,
            due_date=due_date,
            issued_by=issued_by,
            remarks=remarks,
            status=CirculationStatus.ISSUED
        )
        loan.full_clean()
        loan.save()
        locked_res.available_copies -= 1
        locked_res.save(update_fields=['available_copies'])
        return loan

    @transaction.atomic
    def mark_returned(self, fine_inr=Decimal('0.00'), remarks=""):
        if self.status == CirculationStatus.RETURNED:
            return
        locked_res = LibraryResource.objects.select_for_update().get(pk=self.resource_id)
        self.status = CirculationStatus.RETURNED
        self.return_date = timezone.localdate()
        self.fine_inr = fine_inr
        if remarks:
            self.remarks = remarks
        self.save()
        if locked_res.available_copies < locked_res.total_copies:
            locked_res.available_copies += 1
            locked_res.save(update_fields=['available_copies'])

    def __str__(self):
        return f"{self.resource.accession_number} -> {self.borrower.username} ({self.get_status_display()})"


class SafetyComplianceStatus(models.TextChoices):
    COMPLIANT = 'COMPLIANT', _('Safety Audited & Compliant')
    REVIEW_NEEDED = 'REVIEW_NEEDED', _('Safety Audit Due / Review Needed')
    RESTRICTED = 'RESTRICTED', _('Restricted Access (Maintenance)')


class Laboratory(models.Model):
    """
    Academic or research laboratory with capacity, safety compliance, and NBA Criterion 6 link.
    """
    lab_code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=200)
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name='laboratories'
    )
    room_number = models.CharField(max_length=60)
    seating_capacity = models.PositiveIntegerField(default=30)
    in_charge = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='managed_laboratories'
    )
    safety_compliance_status = models.CharField(
        max_length=20,
        choices=SafetyComplianceStatus.choices,
        default=SafetyComplianceStatus.COMPLIANT
    )
    last_safety_audit_date = models.DateField(null=True, blank=True)
    safety_notes = models.TextField(blank=True)
    linked_evidence = models.ForeignKey(
        NBAEvidenceRecord,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='laboratories'
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['department__code', 'lab_code']
        verbose_name = _("Laboratory")
        verbose_name_plural = _("Laboratories")

    def __str__(self):
        return f"[{self.lab_code}] {self.name} ({self.department.code})"


class AssetCategory(models.TextChoices):
    COMPUTING = 'COMPUTING', _('Computing / Servers / Networking')
    LAB_EQUIPMENT = 'LAB_EQUIPMENT', _('Specialized Laboratory Equipment')
    AV_SMARTBOARD = 'AV_SMARTBOARD', _('Audio-Visual / Smart Classroom')
    SAFETY_GEAR = 'SAFETY_GEAR', _('Fire / Electrical / Lab Safety Gear')
    FURNITURE = 'FURNITURE', _('Lab Workbenches & Infrastructure')


class AssetCondition(models.TextChoices):
    OPERATIONAL = 'OPERATIONAL', _('Operational')
    UNDER_MAINTENANCE = 'UNDER_MAINTENANCE', _('Under Maintenance / Repair')
    CALIBRATION_DUE = 'CALIBRATION_DUE', _('Calibration Due')
    CONDEMNED = 'CONDEMNED', _('Condemned / Write-Off')


class AssetItem(models.Model):
    """
    Tracked physical asset or laboratory instrument with custodian and valuation.
    """
    asset_tag = models.CharField(max_length=60, unique=True)
    name = models.CharField(max_length=200)
    category = models.CharField(
        max_length=20,
        choices=AssetCategory.choices,
        default=AssetCategory.LAB_EQUIPMENT
    )
    laboratory = models.ForeignKey(
        Laboratory,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='assets'
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name='assets'
    )
    custodian = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='custodian_assets'
    )
    serial_number = models.CharField(max_length=100, blank=True)
    purchase_date = models.DateField()
    purchase_cost_inr = models.DecimalField(max_digits=12, decimal_places=2)
    warranty_expiry_date = models.DateField(null=True, blank=True)
    condition = models.CharField(
        max_length=25,
        choices=AssetCondition.choices,
        default=AssetCondition.OPERATIONAL
    )
    quantity = models.PositiveIntegerField(default=1)
    specifications = models.TextField(blank=True)

    class Meta:
        ordering = ['department__code', 'asset_tag']
        verbose_name = _("Asset / Equipment Item")
        verbose_name_plural = _("Asset & Equipment Inventory")

    def clean(self):
        super().clean()
        if self.purchase_cost_inr is not None and self.purchase_cost_inr < 0:
            raise ValidationError({'purchase_cost_inr': _("Purchase cost cannot be negative.")})
        if self.quantity < 1:
            raise ValidationError({'quantity': _("Asset quantity must be at least 1.")})
        if self.warranty_expiry_date and self.purchase_date and self.warranty_expiry_date < self.purchase_date:
            raise ValidationError({'warranty_expiry_date': _("Warranty expiry cannot precede purchase date.")})

    def __str__(self):
        return f"[{self.asset_tag}] {self.name} ({self.get_condition_display()})"


class MaintenanceType(models.TextChoices):
    PREVENTIVE = 'PREVENTIVE', _('Preventive Maintenance')
    CALIBRATION = 'CALIBRATION', _('Instrument Calibration')
    REPAIR = 'REPAIR', _('Breakdown Repair')
    SAFETY_INSPECTION = 'SAFETY_INSPECTION', _('Safety Inspection')


class MaintenanceStatus(models.TextChoices):
    SCHEDULED = 'SCHEDULED', _('Scheduled')
    IN_PROGRESS = 'IN_PROGRESS', _('In Progress')
    COMPLETED = 'COMPLETED', _('Completed')


class AssetMaintenanceLog(models.Model):
    """
    Maintenance, repair, calibration, and safety inspection history for assets.
    """
    asset = models.ForeignKey(
        AssetItem,
        on_delete=models.CASCADE,
        related_name='maintenance_logs'
    )
    maintenance_type = models.CharField(
        max_length=25,
        choices=MaintenanceType.choices,
        default=MaintenanceType.PREVENTIVE
    )
    reported_date = models.DateField(default=timezone.localdate)
    completed_date = models.DateField(null=True, blank=True)
    performed_by = models.CharField(max_length=150, help_text=_("Lab technician or external AMC vendor."))
    cost_inr = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    issue_or_scope = models.TextField()
    resolution_notes = models.TextField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=MaintenanceStatus.choices,
        default=MaintenanceStatus.SCHEDULED
    )
    logged_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='logged_maintenances'
    )

    class Meta:
        ordering = ['-reported_date', '-id']
        verbose_name = _("Asset Maintenance Log")
        verbose_name_plural = _("Asset Maintenance Logs")

    def clean(self):
        super().clean()
        if self.completed_date and self.reported_date and self.completed_date < self.reported_date:
            raise ValidationError({'completed_date': _("Completion date cannot precede reported date.")})
        if self.status == MaintenanceStatus.COMPLETED:
            if not self.completed_date:
                raise ValidationError({'completed_date': _("Completion date is required when marking Completed.")})
            if not self.resolution_notes.strip():
                raise ValidationError({'resolution_notes': _("Resolution notes are required when closing maintenance.")})

    def __str__(self):
        return f"{self.asset.asset_tag} - {self.get_maintenance_type_display()} ({self.get_status_display()})"


class LabUtilizationLog(models.Model):
    """
    Records lab utilization hours, student attendance, and pre-session safety briefing confirmation.
    """
    laboratory = models.ForeignKey(
        Laboratory,
        on_delete=models.CASCADE,
        related_name='utilization_logs'
    )
    session_date = models.DateField(default=timezone.localdate)
    hours_used = models.DecimalField(max_digits=4, decimal_places=1, default=Decimal('2.0'))
    student_count = models.PositiveIntegerField(default=30)
    activity_description = models.CharField(max_length=255)
    safety_briefing_confirmed = models.BooleanField(default=True)
    logged_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='logged_lab_sessions'
    )

    class Meta:
        ordering = ['-session_date', '-id']
        verbose_name = _("Lab Utilization Log")
        verbose_name_plural = _("Lab Utilization Logs")

    def clean(self):
        super().clean()
        if self.hours_used is not None and self.hours_used <= 0:
            raise ValidationError({'hours_used': _("Hours used must be strictly positive.")})

    def __str__(self):
        return f"{self.laboratory.lab_code} ({self.session_date}): {self.activity_description[:40]}"
