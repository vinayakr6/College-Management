"""
Models for Phase 9 Module 3: Training, Internships & Placements.
Covers Recruiting Partners, Placement/Internship Drives, Eligibility-Enforced
Applications & Offer Verification, Mandatory VTU Student Internships,
Pre-Placement Training Programs, and NBA Criterion 4 Evidence Linkage.
"""

from decimal import Decimal
from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.institution.models import AcademicYear, Department, Program
from apps.students.models import StudentProfile
from apps.obe.models import NBAEvidenceRecord


class PartnerTier(models.TextChoices):
    PRODUCT = 'PRODUCT', _('Tier-1 Product / R&D')
    SERVICE = 'SERVICE', _('IT Services & Consulting')
    CORE_ENG = 'CORE_ENG', _('Core Engineering / Manufacturing')
    STARTUP = 'STARTUP', _('Startup / Innovation')
    HIGHER_ED = 'HIGHER_ED', _('University / Research Organization')


class RecruitingPartner(models.Model):
    """
    Corporate recruiter or internship host organization.
    """
    name = models.CharField(max_length=200, unique=True)
    industry_sector = models.CharField(max_length=120, help_text=_("e.g. Cloud Software, Embedded Systems, Automotive"))
    partner_tier = models.CharField(
        max_length=20,
        choices=PartnerTier.choices,
        default=PartnerTier.SERVICE
    )
    website = models.URLField(blank=True)
    hr_contact_name = models.CharField(max_length=150, blank=True)
    hr_contact_email = models.EmailField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']
        verbose_name = _("Recruiting Partner")
        verbose_name_plural = _("Recruiting Partners")

    def __str__(self):
        return f"{self.name} ({self.get_partner_tier_display()})"


class DriveType(models.TextChoices):
    FULL_TIME = 'FULL_TIME', _('Full-Time Campus Placement')
    INTERNSHIP = 'INTERNSHIP', _('Summer / Final-Semester Internship')
    INTERNSHIP_PPO = 'INTERNSHIP_PPO', _('Internship + Pre-Placement Offer (PPO)')


class DriveStatus(models.TextChoices):
    ANNOUNCED = 'ANNOUNCED', _('Announced')
    APPLICATIONS_OPEN = 'APPLICATIONS_OPEN', _('Applications Open')
    SHORTLISTING = 'SHORTLISTING', _('Shortlisting / Assessments')
    INTERVIEWS = 'INTERVIEWS', _('Interviews Ongoing')
    COMPLETED = 'COMPLETED', _('Drive Completed')
    CANCELLED = 'CANCELLED', _('Cancelled')


class PlacementDrive(models.Model):
    """
    Campus recruitment or internship selection drive with explicit program & CGPA eligibility criteria.
    """
    drive_code = models.CharField(max_length=50, unique=True, help_text=_("e.g. PLC-2024-INFY-01"))
    company = models.ForeignKey(
        RecruitingPartner,
        on_delete=models.PROTECT,
        related_name='drives'
    )
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name='placement_drives'
    )
    drive_type = models.CharField(
        max_length=20,
        choices=DriveType.choices,
        default=DriveType.FULL_TIME
    )
    job_role = models.CharField(max_length=180, help_text=_("e.g. Software Development Engineer"))
    package_lpa = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
        help_text=_("Annual CTC in Lakhs Per Annum (LPA) for full-time/PPO offers.")
    )
    stipend_inr = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text=_("Monthly stipend in INR for internships.")
    )
    eligible_programs = models.ManyToManyField(
        Program,
        blank=True,
        related_name='eligible_placement_drives',
        help_text=_("Leave empty if open to all active degree programs.")
    )
    min_cgpa_cutoff = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        default=Decimal('6.00'),
        help_text=_("Minimum CGPA threshold required to apply (0.00 to 10.00).")
    )
    application_deadline = models.DateField()
    drive_date = models.DateField()
    status = models.CharField(
        max_length=20,
        choices=DriveStatus.choices,
        default=DriveStatus.APPLICATIONS_OPEN
    )
    coordinator = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='coordinated_drives'
    )
    description = models.TextField(blank=True)
    linked_evidence = models.ForeignKey(
        NBAEvidenceRecord,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='placement_drives'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-drive_date', 'drive_code']
        verbose_name = _("Placement Drive")
        verbose_name_plural = _("Placement Drives")

    def clean(self):
        super().clean()
        if self.application_deadline and self.drive_date and self.application_deadline > self.drive_date:
            raise ValidationError({'application_deadline': _("Application deadline cannot be after the drive date.")})
        if self.min_cgpa_cutoff is not None and not (Decimal('0.00') <= self.min_cgpa_cutoff <= Decimal('10.00')):
            raise ValidationError({'min_cgpa_cutoff': _("CGPA cutoff must be between 0.00 and 10.00.")})
        if self.package_lpa is not None and self.package_lpa <= 0:
            raise ValidationError({'package_lpa': _("Package LPA must be positive.")})
        if self.stipend_inr is not None and self.stipend_inr < 0:
            raise ValidationError({'stipend_inr': _("Stipend cannot be negative.")})

    def __str__(self):
        return f"[{self.drive_code}] {self.company.name} - {self.job_role}"


class ApplicationStatus(models.TextChoices):
    APPLIED = 'APPLIED', _('Applied')
    SHORTLISTED = 'SHORTLISTED', _('Shortlisted for Test / Interview')
    INTERVIEWED = 'INTERVIEWED', _('Interview Completed')
    OFFERED = 'OFFERED', _('Offer Extended')
    ACCEPTED = 'ACCEPTED', _('Offer Accepted')
    DECLINED = 'DECLINED', _('Offer Declined')
    REJECTED = 'REJECTED', _('Not Selected')
    WITHDRAWN = 'WITHDRAWN', _('Withdrawn by Student')


class PlacementApplication(models.Model):
    """
    Individual student application, screening progression, and verified offer record.
    Enforces drive CGPA and eligible-program boundaries.
    """
    drive = models.ForeignKey(
        PlacementDrive,
        on_delete=models.CASCADE,
        related_name='applications'
    )
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.PROTECT,
        related_name='placement_applications'
    )
    reported_cgpa = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        help_text=_("Student's verified cumulative CGPA at time of application.")
    )
    status = models.CharField(
        max_length=20,
        choices=ApplicationStatus.choices,
        default=ApplicationStatus.APPLIED
    )
    offer_letter_ref = models.CharField(
        max_length=120,
        blank=True,
        help_text=_("Official offer reference code or letter number for NBA Criterion 4 verification.")
    )
    offered_ctc_lpa = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True
    )
    verified_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='verified_placement_offers'
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    remarks = models.CharField(max_length=255, blank=True)
    applied_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('drive', 'student')
        ordering = ['-applied_at']
        verbose_name = _("Placement Application")
        verbose_name_plural = _("Placement Applications")

    def clean(self):
        super().clean()
        if self.reported_cgpa is not None and not (Decimal('0.00') <= self.reported_cgpa <= Decimal('10.00')):
            raise ValidationError({'reported_cgpa': _("CGPA must be between 0.00 and 10.00.")})

        if self.drive_id and self.student_id:
            if self.reported_cgpa is not None and self.reported_cgpa < self.drive.min_cgpa_cutoff:
                raise ValidationError({
                    'reported_cgpa': _(
                        f"Student CGPA ({self.reported_cgpa}) is below drive cutoff ({self.drive.min_cgpa_cutoff})."
                    )
                })
            eligible_progs = self.drive.eligible_programs.all()
            if eligible_progs.exists() and self.student.program not in eligible_progs:
                raise ValidationError({
                    'student': _(
                        f"Program '{self.student.program.code}' is not eligible for drive '{self.drive.drive_code}'."
                    )
                })

        if self.status in [ApplicationStatus.OFFERED, ApplicationStatus.ACCEPTED]:
            if self.offered_ctc_lpa is None and (not self.drive_id or (self.drive.package_lpa is None and self.drive.stipend_inr is None)):
                raise ValidationError({'offered_ctc_lpa': _("Offered CTC/compensation must be specified for offers.")})

    def __str__(self):
        return f"{self.student.usn} -> {self.drive.drive_code} ({self.get_status_display()})"


class InternshipStatus(models.TextChoices):
    PROPOSED = 'PROPOSED', _('Proposed / NOC Requested')
    APPROVED = 'APPROVED', _('Approved by Dept / Placement Cell')
    IN_PROGRESS = 'IN_PROGRESS', _('Internship Ongoing')
    COMPLETED = 'COMPLETED', _('Completed (Report Submitted)')
    EVALUATED = 'EVALUATED', _('Evaluated & Graded')


class StudentInternship(models.Model):
    """
    Mandatory VTU or summer industrial internship with mentor tracking and evaluation.
    """
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.PROTECT,
        related_name='internships'
    )
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name='student_internships'
    )
    organization_name = models.CharField(max_length=200)
    domain = models.CharField(max_length=150, help_text=_("e.g. Backend Engineering, VLSI Verification, Embedded IoT"))
    external_mentor = models.CharField(max_length=150, blank=True)
    faculty_mentor = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='mentored_internships'
    )
    start_date = models.DateField()
    end_date = models.DateField()
    duration_weeks = models.PositiveSmallIntegerField(default=4)
    stipend_inr = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    status = models.CharField(
        max_length=20,
        choices=InternshipStatus.choices,
        default=InternshipStatus.PROPOSED
    )
    report_submitted = models.BooleanField(default=False)
    evaluation_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text=_("Evaluation score out of 100.")
    )
    evaluation_remarks = models.TextField(blank=True)
    linked_evidence = models.ForeignKey(
        NBAEvidenceRecord,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='student_internships'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-start_date', 'student__usn']
        verbose_name = _("Student Internship")
        verbose_name_plural = _("Student Internships")

    def clean(self):
        super().clean()
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({'end_date': _("End date cannot precede start date.")})
        if self.duration_weeks < 1:
            raise ValidationError({'duration_weeks': _("Internship duration must be at least 1 week.")})
        if self.evaluation_score is not None and not (Decimal('0.00') <= self.evaluation_score <= Decimal('100.00')):
            raise ValidationError({'evaluation_score': _("Evaluation score must be between 0 and 100.")})
        if self.status == InternshipStatus.EVALUATED:
            if not self.report_submitted:
                raise ValidationError({'report_submitted': _("Internship report must be submitted before evaluation.")})
            if self.evaluation_score is None:
                raise ValidationError({'evaluation_score': _("Evaluation score is required when marking Evaluated.")})

    def __str__(self):
        return f"{self.student.usn} @ {self.organization_name} ({self.get_status_display()})"


class TrainingStatus(models.TextChoices):
    SCHEDULED = 'SCHEDULED', _('Scheduled')
    ONGOING = 'ONGOING', _('Ongoing')
    COMPLETED = 'COMPLETED', _('Completed')
    CANCELLED = 'CANCELLED', _('Cancelled')


class TrainingProgram(models.Model):
    """
    Aptitude, coding, communication, and mock-interview readiness programs.
    """
    title = models.CharField(max_length=255)
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name='placement_trainings'
    )
    department = models.ForeignKey(
        Department,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='placement_trainings',
        help_text=_("Leave blank for institution-wide placement training.")
    )
    trainer_or_vendor = models.CharField(max_length=200)
    focus_area = models.CharField(max_length=150, help_text=_("e.g. DSA & Coding, Quantitative Aptitude, Mock Interviews"))
    start_date = models.DateField()
    end_date = models.DateField()
    participants_count = models.PositiveIntegerField(default=0)
    status = models.CharField(
        max_length=20,
        choices=TrainingStatus.choices,
        default=TrainingStatus.SCHEDULED
    )
    coordinator = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='coordinated_trainings'
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-start_date', 'title']
        verbose_name = _("Pre-Placement Training Program")
        verbose_name_plural = _("Pre-Placement Training Programs")

    def clean(self):
        super().clean()
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({'end_date': _("End date cannot precede start date.")})

    def __str__(self):
        return f"{self.title} ({self.academic_year.name})"
