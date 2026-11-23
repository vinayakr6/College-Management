"""
Models for NBA Accreditation, IQAC Evidence Readiness, and SAR Reporting.
Governs accreditation cycles, evidence readiness audits across official NBA criteria,
versioned SAR Criterion 3 reports, calculation traceability, and human peer-review workflows.
Preserves strict 11-PO / 12-PO coexistence in reporting and metrics.
"""

from decimal import Decimal
from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from apps.institution.models import (
    Program, AcademicRegulationScheme, AcademicYear, OutcomeFrameworkType
)
from apps.obe.models import NBAEvidenceRecord


class AccreditationTier(models.TextChoices):
    TIER_1 = 'TIER_1', _('Tier-I (Autonomous Institutions / University Departments)')
    TIER_2 = 'TIER_2', _('Tier-II (Affiliated Engineering Colleges)')


class CycleStatus(models.TextChoices):
    PLANNING = 'PLANNING', _('Planning & Setup')
    DATA_COLLECTION = 'DATA_COLLECTION', _('Data & Evidence Collection')
    INTERNAL_AUDIT = 'INTERNAL_AUDIT', _('Internal IQAC Audit')
    UNDER_REVIEW = 'UNDER_REVIEW', _('SAR Peer Review')
    SUBMITTED = 'SUBMITTED', _('Submitted to NBA')
    ACCREDITED = 'ACCREDITED', _('Accredited')
    REVISION_REQUIRED = 'REVISION_REQUIRED', _('Revision Required')


class NBACycle(models.Model):
    """
    Accreditation cycle for an academic program (e.g. 3-year or 6-year NBA accreditation window).
    Links the program, VTU regulation scheme, and the assessment years (CAY, CAYm1, CAYm2).
    """
    name = models.CharField(
        max_length=200,
        help_text=_("e.g. B.E. CSE NBA Tier-II Accreditation (2024-2027)")
    )
    program = models.ForeignKey(
        Program,
        on_delete=models.CASCADE,
        related_name='nba_cycles'
    )
    tier = models.CharField(
        max_length=10,
        choices=AccreditationTier.choices,
        default=AccreditationTier.TIER_2
    )
    scheme = models.ForeignKey(
        AcademicRegulationScheme,
        on_delete=models.PROTECT,
        related_name='nba_cycles',
        help_text=_("Academic regulation scheme governing this cycle (preserves 11-PO vs 12-PO framework).")
    )
    cay_academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name='cay_nba_cycles',
        help_text=_("Current Academic Year (CAY)")
    )
    cay_minus_1 = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name='caym1_nba_cycles',
        null=True,
        blank=True,
        help_text=_("Previous Academic Year (CAYm1)")
    )
    cay_minus_2 = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name='caym2_nba_cycles',
        null=True,
        blank=True,
        help_text=_("Pre-previous Academic Year (CAYm2)")
    )
    coordinator = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='coordinated_nba_cycles',
        help_text=_("Faculty or IQAC coordinator leading this SAR cycle.")
    )
    status = models.CharField(
        max_length=25,
        choices=CycleStatus.choices,
        default=CycleStatus.PLANNING
    )
    target_submission_date = models.DateField(
        null=True,
        blank=True,
        help_text=_("Target submission date for the NBA Self-Assessment Report (SAR).")
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = _("NBA Accreditation Cycle")
        verbose_name_plural = _("NBA Accreditation Cycles")

    def __str__(self):
        return f"{self.name} [{self.get_tier_display()}] - {self.get_status_display()}"

    @property
    def outcome_framework(self):
        return self.scheme.outcome_framework

    @property
    def po_count(self):
        return 11 if self.outcome_framework == OutcomeFrameworkType.FRAMEWORK_11_PO else 12


class NBACriterion(models.Model):
    """
    Standard NBA Accreditation Criterion (Criteria 1 through 10 in UG Engineering Manual).
    """
    criterion_number = models.PositiveSmallIntegerField(
        help_text=_("Criterion number: 1 through 10")
    )
    title = models.CharField(
        max_length=255,
        help_text=_("Official NBA Criterion title, e.g. Course Outcomes and Program Outcomes")
    )
    tier = models.CharField(
        max_length=10,
        choices=AccreditationTier.choices,
        default=AccreditationTier.TIER_2
    )
    max_marks = models.PositiveIntegerField(
        default=100,
        help_text=_("Maximum marks allocated to this criterion (e.g. 120 for Criterion 3 in Tier-II)")
    )
    description = models.TextField(
        blank=True,
        help_text=_("Scope, criteria summary, and evaluator evaluation rubrics.")
    )

    class Meta:
        ordering = ['tier', 'criterion_number']
        unique_together = ('tier', 'criterion_number')
        verbose_name = _("NBA Criterion")
        verbose_name_plural = _("NBA Criteria")

    def __str__(self):
        return f"Criterion {self.criterion_number}: {self.title} ({self.max_marks} Marks)"


class NBASubCriterion(models.Model):
    """
    Sub-sections of an NBA Criterion (e.g. Criterion 3.1, 3.2, 3.3).
    """
    criterion = models.ForeignKey(
        NBACriterion,
        on_delete=models.CASCADE,
        related_name='sub_criteria'
    )
    code = models.CharField(
        max_length=20,
        help_text=_("e.g. 3.1, 3.1.1, 3.2, 3.3")
    )
    title = models.CharField(
        max_length=255,
        help_text=_("e.g. Attainment of Course Outcomes")
    )
    max_marks = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text=_("Allocated marks for this specific sub-criterion.")
    )
    description = models.TextField(
        blank=True,
        help_text=_("Guidelines, required tables, and evidence checklists.")
    )

    class Meta:
        ordering = ['criterion', 'code']
        unique_together = ('criterion', 'code')
        verbose_name = _("NBA Sub-Criterion")
        verbose_name_plural = _("NBA Sub-Criteria")

    def __str__(self):
        return f"{self.code} - {self.title} ({self.max_marks}M)"


class ReadinessStatus(models.TextChoices):
    MISSING = 'MISSING', _('Missing / Not Started')
    IN_PROGRESS = 'IN_PROGRESS', _('In Progress')
    SUBMITTED = 'SUBMITTED', _('Submitted for Review')
    VERIFIED = 'VERIFIED', _('Verified & Approved')
    REVISION_REQUESTED = 'REVISION_REQUESTED', _('Revision Requested')


class EvidenceReadinessItem(models.Model):
    """
    Checklist item representing a discrete evidence artifact required for a sub-criterion.
    Aggregates into an overall Evidence Readiness Score per criterion and program.
    """
    cycle = models.ForeignKey(
        NBACycle,
        on_delete=models.CASCADE,
        related_name='readiness_items'
    )
    sub_criterion = models.ForeignKey(
        NBASubCriterion,
        on_delete=models.CASCADE,
        related_name='readiness_items'
    )
    title = models.CharField(
        max_length=255,
        help_text=_("e.g. Course File & CO-PO Articulation Matrix, Exit Surveys, CIE-SEE Marksheets")
    )
    is_mandatory = models.BooleanField(
        default=True,
        help_text=_("Whether this evidence is mandatory for SAR submission.")
    )
    linked_evidence_records = models.ManyToManyField(
        NBAEvidenceRecord,
        blank=True,
        related_name='nba_readiness_items',
        help_text=_("Existing evidence records linked to this readiness item.")
    )
    status = models.CharField(
        max_length=25,
        choices=ReadinessStatus.choices,
        default=ReadinessStatus.MISSING
    )
    verified_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='verified_readiness_items'
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True, help_text=_("Audit remarks or deficiency notes."))
    readiness_score = models.PositiveSmallIntegerField(
        default=0,
        help_text=_("Readiness estimate percentage (0 to 100).")
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['sub_criterion', 'id']
        verbose_name = _("Evidence Readiness Item")
        verbose_name_plural = _("Evidence Readiness Items")

    def __str__(self):
        return f"[{self.sub_criterion.code}] {self.title} ({self.get_status_display()})"


class SARCriterionType(models.TextChoices):
    CRITERION_3 = 'CRITERION_3', _('Criterion 3: Course Outcomes & Program Outcomes')
    COMPREHENSIVE = 'COMPREHENSIVE', _('Comprehensive Self-Assessment Report')


class SARSnapshotStatus(models.TextChoices):
    DRAFT = 'DRAFT', _('Draft Formulation')
    SUBMITTED_TO_HOD = 'SUBMITTED_TO_HOD', _('Submitted for HOD Review')
    HOD_APPROVED = 'HOD_APPROVED', _('HOD Endorsed')
    IQAC_APPROVED = 'IQAC_APPROVED', _('IQAC Committee Approved')
    PRINCIPAL_APPROVED = 'PRINCIPAL_APPROVED', _('Principal Sign-off')
    FROZEN_LOCKED = 'FROZEN_LOCKED', _('Locked & Frozen for SAR Submission')


class SARDraftSnapshot(models.Model):
    """
    Versioned, immutable snapshot of an NBA SAR section (particularly Criterion 3).
    Stores exact tabular calculations, missing-data warnings, and full mathematical traceability.
    Once locked/frozen, it cannot be modified; any recalculation requires creating a new version.
    """
    cycle = models.ForeignKey(
        NBACycle,
        on_delete=models.CASCADE,
        related_name='sar_snapshots'
    )
    criterion_type = models.CharField(
        max_length=20,
        choices=SARCriterionType.choices,
        default=SARCriterionType.CRITERION_3
    )
    title = models.CharField(
        max_length=255,
        help_text=_("e.g. SAR Criterion 3 Report - CAY 2024-2025 (Draft v1)")
    )
    version = models.PositiveIntegerField(
        default=1,
        help_text=_("Monotonically increasing version number for this cycle and criterion.")
    )
    status = models.CharField(
        max_length=25,
        choices=SARSnapshotStatus.choices,
        default=SARSnapshotStatus.DRAFT
    )
    is_locked = models.BooleanField(
        default=False,
        help_text=_("Frozen snapshots are permanently read-only and serve as formal audit records.")
    )

    # Core SAR Criterion 3 Tabular Data (JSON)
    # Includes: table_3_1_1 (COs), table_3_1_2 (sample CO-PO matrices),
    # table_3_1_3 (program articulation matrix), table_3_2_2 (CO attainment records),
    # table_3_3_2 (PO/PSO attainment summary matrix)
    table_data = models.JSONField(
        default=dict,
        help_text=_("Compiled structured data formatted strictly for official NBA tables.")
    )

    # Data Gap Diagnostics
    missing_data_warnings = models.JSONField(
        default=list,
        help_text=_("List of identified gaps (e.g. unmapped COs, missing marks, missing indirect surveys).")
    )

    # Calculation Traceability & Audit Metadata
    traceability_summary = models.JSONField(
        default=dict,
        help_text=_("Traceability lineage: linked CourseOffering IDs, AttainmentRun IDs, and formulas.")
    )

    # Workflow & Authorship
    created_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='created_sar_snapshots'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    approved_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='approved_sar_snapshots'
    )
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['cycle', 'criterion_type', '-version']
        unique_together = ('cycle', 'criterion_type', 'version')
        verbose_name = _("SAR Draft Snapshot")
        verbose_name_plural = _("SAR Draft Snapshots")

    def __str__(self):
        lock_str = " 🔒 [FROZEN]" if self.is_locked else ""
        return f"{self.title} v{self.version} ({self.get_status_display()}){lock_str}"

    def clean(self):
        super().clean()
        if self.pk:
            old = SARDraftSnapshot.objects.filter(pk=self.pk).first()
            if old and old.is_locked:
                # If was already locked, prohibit any changes other than nothing
                if (old.table_data != self.table_data or
                    old.missing_data_warnings != self.missing_data_warnings or
                    old.traceability_summary != self.traceability_summary):
                    raise ValidationError(_("This SAR Snapshot is permanently locked/frozen and cannot be mutated. Create a new revision version instead."))

    def freeze(self, user):
        """
        Permanently locks the snapshot for formal accreditation submission.
        """
        self.status = SARSnapshotStatus.FROZEN_LOCKED
        self.is_locked = True
        self.approved_by = user
        from django.utils import timezone
        self.approved_at = timezone.now()
        self.save()


class ReviewAction(models.TextChoices):
    ENDORSE = 'ENDORSE', _('Endorse & Advance Workflow')
    REQUEST_CHANGES = 'REQUEST_CHANGES', _('Request Revisions')
    APPROVE = 'APPROVE', _('Formal Approval')
    FREEZE = 'FREEZE', _('Freeze and Lock for Submission')


class SARPeerReview(models.Model):
    """
    Audit record of formal peer review and sign-off by HOD, IQAC Coordinator, or Principal.
    """
    snapshot = models.ForeignKey(
        SARDraftSnapshot,
        on_delete=models.CASCADE,
        related_name='peer_reviews'
    )
    reviewer = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='sar_peer_reviews'
    )
    reviewer_role = models.CharField(
        max_length=30,
        help_text=_("Role under which review was performed (e.g. HOD, IQAC_NBA, PRINCIPAL)")
    )
    action = models.CharField(
        max_length=25,
        choices=ReviewAction.choices
    )
    comments = models.TextField(
        help_text=_("Mandatory peer review critique, verification observations, or revision instructions.")
    )
    checklist = models.JSONField(
        default=dict,
        help_text=_("Standard verification criteria confirmed by the reviewer.")
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = _("SAR Peer Review")
        verbose_name_plural = _("SAR Peer Reviews")

    def __str__(self):
        return f"{self.reviewer_role} {self.get_action_display()} on {self.snapshot.title} by {self.reviewer.username}"
