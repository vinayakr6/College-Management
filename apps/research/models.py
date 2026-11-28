"""
Models for Phase 9 Module 2: Research, Innovation, Patents & Student Projects.
Covers Faculty/Institutional Publications, Funded Research Grants & Consultancy,
Patents/IP Filings, and Student Capstone/Mini Projects with 11-PO / 12-PO
scheme awareness and NBA Criterion 3 & 5 evidence linkage.
"""

import re
from decimal import Decimal
from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.institution.models import (
    AcademicRegulationScheme, AcademicYear, Department,
    OutcomeFrameworkType, Program
)
from apps.students.models import StudentProfile
from apps.obe.models import NBAEvidenceRecord


class PublicationType(models.TextChoices):
    JOURNAL_SCI = 'JOURNAL_SCI', _('Journal (SCI / Web of Science)')
    JOURNAL_SCOPUS = 'JOURNAL_SCOPUS', _('Journal (Scopus Indexed)')
    JOURNAL_UGC = 'JOURNAL_UGC', _('Journal (UGC CARE / Peer-Reviewed)')
    CONFERENCE_INT = 'CONFERENCE_INT', _('International Conference (IEEE/Springer/ACM)')
    CONFERENCE_NAT = 'CONFERENCE_NAT', _('National Conference')
    BOOK_CHAPTER = 'BOOK_CHAPTER', _('Book / Book Chapter')


class PublicationStatus(models.TextChoices):
    SUBMITTED = 'SUBMITTED', _('Submitted / Under Review')
    ACCEPTED = 'ACCEPTED', _('Accepted for Publication')
    PUBLISHED = 'PUBLISHED', _('Published (Pending Verification)')
    VERIFIED = 'VERIFIED', _('Verified for NBA Criteria 5')


class ResearchPublication(models.Model):
    """
    Faculty & institutional scholarly publications mapped to academic year,
    department, indexing tier, verification workflow, and NBA Evidence Vault.
    """
    title = models.CharField(max_length=300)
    publication_type = models.CharField(
        max_length=25,
        choices=PublicationType.choices,
        default=PublicationType.JOURNAL_SCOPUS
    )
    journal_or_conference_name = models.CharField(max_length=255)
    issn_isbn = models.CharField(max_length=60, blank=True, help_text=_("ISSN or ISBN identifier."))
    doi_or_url = models.CharField(max_length=255, blank=True, help_text=_("DOI (e.g. 10.1109/...) or publisher URL."))
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name='research_publications'
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name='research_publications'
    )
    lead_author = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='lead_publications'
    )
    co_authors_text = models.CharField(
        max_length=300,
        blank=True,
        help_text=_("Co-author names (including student or external collaborators).")
    )
    publication_date = models.DateField(null=True, blank=True)
    volume_issue_pages = models.CharField(max_length=100, blank=True)
    indexing = models.CharField(
        max_length=100,
        blank=True,
        help_text=_("e.g. SCIE Q1, Scopus, IEEE Xplore, UGC CARE")
    )
    citation_count = models.PositiveIntegerField(default=0)
    status = models.CharField(
        max_length=20,
        choices=PublicationStatus.choices,
        default=PublicationStatus.PUBLISHED
    )
    verified_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='verified_publications'
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    linked_evidence = models.ForeignKey(
        NBAEvidenceRecord,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='research_publications'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-academic_year__start_date', '-publication_date', '-created_at']
        verbose_name = _("Research Publication")
        verbose_name_plural = _("Research Publications")

    def clean(self):
        super().clean()
        if self.status == PublicationStatus.VERIFIED:
            if not (self.issn_isbn.strip() or self.doi_or_url.strip()):
                raise ValidationError(
                    _("Verified publications must include an ISSN/ISBN or DOI/URL for NBA audit traceability.")
                )
            if not self.publication_date:
                raise ValidationError({'publication_date': _("Publication date is required before verification.")})

    def __str__(self):
        return f"{self.title[:60]} ({self.get_publication_type_display()})"


class EngagementType(models.TextChoices):
    SPONSORED_GRANT = 'SPONSORED_GRANT', _('Sponsored Research Grant (DST/AICTE/VGST/ISRO)')
    CONSULTANCY = 'CONSULTANCY', _('Industry Consultancy Assignment')
    SEED_GRANT = 'SEED_GRANT', _('Institutional Seed Money Grant')


class GrantStatus(models.TextChoices):
    PROPOSED = 'PROPOSED', _('Proposal Submitted')
    SANCTIONED = 'SANCTIONED', _('Sanctioned')
    ONGOING = 'ONGOING', _('Ongoing Execution')
    COMPLETED = 'COMPLETED', _('Completed & Audited')


class ResearchGrantConsultancy(models.Model):
    """
    Sponsored research grants, industry consultancy projects, and institutional seed funds.
    """
    project_code = models.CharField(max_length=50, unique=True)
    title = models.CharField(max_length=255)
    engagement_type = models.CharField(
        max_length=25,
        choices=EngagementType.choices,
        default=EngagementType.SPONSORED_GRANT
    )
    funding_agency = models.CharField(max_length=200, help_text=_("Sponsoring agency or client organization."))
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name='research_grants'
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name='research_grants'
    )
    principal_investigator = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='led_grants'
    )
    co_investigators = models.CharField(max_length=255, blank=True)
    sanctioned_amount_inr = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        help_text=_("Total sanctioned grant/consultancy value in INR.")
    )
    amount_received_inr = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text=_("Actual funds disbursed/received to date in INR.")
    )
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=GrantStatus.choices,
        default=GrantStatus.SANCTIONED
    )
    deliverables_summary = models.TextField(blank=True)
    approved_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='approved_grants'
    )
    linked_evidence = models.ForeignKey(
        NBAEvidenceRecord,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='research_grants'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-start_date', 'project_code']
        verbose_name = _("Research Grant / Consultancy")
        verbose_name_plural = _("Research Grants & Consultancies")

    def clean(self):
        super().clean()
        if self.sanctioned_amount_inr is not None and self.sanctioned_amount_inr <= 0:
            raise ValidationError({'sanctioned_amount_inr': _("Sanctioned amount must be strictly positive.")})
        if self.amount_received_inr is not None and self.amount_received_inr < 0:
            raise ValidationError({'amount_received_inr': _("Received amount cannot be negative.")})
        if (self.sanctioned_amount_inr is not None and self.amount_received_inr is not None
                and self.amount_received_inr > self.sanctioned_amount_inr):
            raise ValidationError(
                {'amount_received_inr': _("Received amount cannot exceed the sanctioned grant amount.")}
            )
        if self.end_date and self.start_date and self.end_date < self.start_date:
            raise ValidationError({'end_date': _("End date cannot precede start date.")})
        if self.status == GrantStatus.COMPLETED and not self.deliverables_summary.strip():
            raise ValidationError(
                {'deliverables_summary': _("Deliverables summary must be recorded before closing as Completed.")}
            )

    def __str__(self):
        return f"[{self.project_code}] {self.title} (INR {self.sanctioned_amount_inr})"


class PatentStatus(models.TextChoices):
    FILED = 'FILED', _('Application Filed')
    PUBLISHED = 'PUBLISHED', _('Published in Patent Journal')
    EXAMINED = 'EXAMINED', _('Under Examination')
    GRANTED = 'GRANTED', _('Patent Granted')


class PatentRecord(models.Model):
    """
    Intellectual Property & Patent filings by faculty and students.
    """
    application_number = models.CharField(max_length=60, unique=True)
    title = models.CharField(max_length=255)
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name='patents'
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name='patents'
    )
    lead_inventor = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='led_patents'
    )
    inventors_list = models.TextField(help_text=_("Comma-separated list of all co-inventors."))
    filing_date = models.DateField()
    publication_date = models.DateField(null=True, blank=True)
    grant_date = models.DateField(null=True, blank=True)
    patent_office = models.CharField(max_length=120, default="Indian Patent Office (IPO)")
    status = models.CharField(
        max_length=20,
        choices=PatentStatus.choices,
        default=PatentStatus.FILED
    )
    abstract = models.TextField(blank=True)
    verified_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='verified_patents'
    )
    linked_evidence = models.ForeignKey(
        NBAEvidenceRecord,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='patents'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-filing_date', 'application_number']
        verbose_name = _("Patent / IP Record")
        verbose_name_plural = _("Patents & IP Records")

    def clean(self):
        super().clean()
        if self.publication_date and self.filing_date and self.publication_date < self.filing_date:
            raise ValidationError({'publication_date': _("Publication date cannot precede filing date.")})
        if self.status == PatentStatus.GRANTED and not self.grant_date:
            raise ValidationError({'grant_date': _("Grant date is required when status is Granted.")})
        if self.grant_date and self.filing_date and self.grant_date < self.filing_date:
            raise ValidationError({'grant_date': _("Grant date cannot precede filing date.")})

    def __str__(self):
        return f"{self.application_number}: {self.title[:60]} ({self.get_status_display()})"


class ProjectCategory(models.TextChoices):
    MAJOR_CAPSTONE = 'MAJOR_CAPSTONE', _('Final Year Major Capstone Project')
    MINI_PROJECT = 'MINI_PROJECT', _('Semester Mini Project')
    HACKATHON_INNOVATION = 'HACKATHON_INNOVATION', _('Funded / Innovation Prototype')
    SOCIETAL = 'SOCIETAL', _('Societal / Interdisciplinary Project')


class ProjectStatus(models.TextChoices):
    PROPOSED = 'PROPOSED', _('Synopsis Submitted')
    SYNOPSIS_APPROVED = 'SYNOPSIS_APPROVED', _('Synopsis Approved by Guide/PAC')
    IN_PROGRESS = 'IN_PROGRESS', _('Implementation In Progress')
    EVALUATED = 'EVALUATED', _('Evaluated & Graded')
    COMPLETED = 'COMPLETED', _('Completed & Archived')


class StudentProject(models.Model):
    """
    Student Major/Mini/Innovation project explicitly linked to Program and
    Regulation Scheme to guarantee 11-PO / 12-PO compliance on PO alignments.
    """
    project_code = models.CharField(max_length=50, unique=True)
    title = models.CharField(max_length=255)
    category = models.CharField(
        max_length=25,
        choices=ProjectCategory.choices,
        default=ProjectCategory.MAJOR_CAPSTONE
    )
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name='student_projects'
    )
    program = models.ForeignKey(
        Program,
        on_delete=models.PROTECT,
        related_name='student_projects'
    )
    scheme = models.ForeignKey(
        AcademicRegulationScheme,
        on_delete=models.PROTECT,
        related_name='student_projects',
        help_text=_("Governing VTU scheme (11-PO for 2025+, 12-PO for pre-2025).")
    )
    guide = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='guided_student_projects'
    )
    external_industry_mentor = models.CharField(max_length=200, blank=True)
    domain_area = models.CharField(max_length=120, help_text=_("e.g. AI/ML, Embedded IoT, Cloud Security"))
    abstract = models.TextField()
    target_po_codes = models.CharField(
        max_length=150,
        blank=True,
        help_text=_("Comma-separated POs addressed, e.g. PO1, PO3, PO5, PO9, PO11.")
    )
    status = models.CharField(
        max_length=20,
        choices=ProjectStatus.choices,
        default=ProjectStatus.PROPOSED
    )
    evaluation_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text=_("Final evaluation marks out of 100.")
    )
    evaluation_remarks = models.TextField(blank=True)
    approved_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='approved_student_projects'
    )
    linked_evidence = models.ForeignKey(
        NBAEvidenceRecord,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='student_projects'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-academic_year__start_date', 'project_code']
        verbose_name = _("Student Project")
        verbose_name_plural = _("Student Projects")

    def clean(self):
        super().clean()
        # Strict 11-PO vs 12-PO outcome coexistence validation
        if self.target_po_codes and self.scheme_id:
            tokens = [t.strip().upper() for t in re.split(r'[,\s]+', self.target_po_codes) if t.strip()]
            if self.scheme.outcome_framework == OutcomeFrameworkType.FRAMEWORK_11_PO and 'PO12' in tokens:
                raise ValidationError({
                    'target_po_codes': _(
                        f"Scheme '{self.scheme.name}' uses the 11-PO framework (PO1–PO11). "
                        "PO12 cannot be mapped to a 2025+ scheme project."
                    )
                })
        if self.evaluation_score is not None and not (Decimal('0.00') <= self.evaluation_score <= Decimal('100.00')):
            raise ValidationError({'evaluation_score': _("Evaluation score must be between 0 and 100.")})
        if self.status in [ProjectStatus.EVALUATED, ProjectStatus.COMPLETED] and self.evaluation_score is None:
            raise ValidationError({'evaluation_score': _("Evaluation score is required before marking Evaluated/Completed.")})

    def __str__(self):
        return f"[{self.project_code}] {self.title} ({self.scheme.name})"


class StudentProjectMember(models.Model):
    """
    Individual student team member participating in a StudentProject.
    """
    project = models.ForeignKey(
        StudentProject,
        on_delete=models.CASCADE,
        related_name='team_members'
    )
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.PROTECT,
        related_name='project_memberships'
    )
    role_in_team = models.CharField(
        max_length=80,
        default="Team Member",
        help_text=_("e.g. Team Lead, Firmware Developer, ML Lead")
    )

    class Meta:
        unique_together = ('project', 'student')
        verbose_name = _("Student Project Member")
        verbose_name_plural = _("Student Project Members")

    def __str__(self):
        return f"{self.student.usn} ({self.role_in_team}) - {self.project.project_code}"
