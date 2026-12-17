"""
Models for institutional hierarchy, academic structure, and VTU regulation schemes.
Enforces the mandatory coexistence of 11-PO (2025 onwards) and 12-PO (pre-2025) schemes,
and captures official verification metadata to preserve historical academic truth.
"""

from decimal import Decimal
from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _


class Institution(models.Model):
    """
    Apex organizational unit representing the college or campus.
    """
    name = models.CharField(max_length=255, default="College of Engineering & Technology")
    code = models.CharField(max_length=50, unique=True, help_text=_("Institutional AISHE / VTU college code, e.g., 1VA"))
    university_affiliation = models.CharField(
        max_length=255,
        default="Visvesvaraya Technological University (VTU), Belagavi"
    )
    established_year = models.PositiveIntegerField(default=2000)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, default="Bengaluru")
    state = models.CharField(max_length=100, default="Karnataka")
    pincode = models.CharField(max_length=20, default="560001")
    website = models.URLField(blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)

    class Meta:
        verbose_name = _("Institution")
        verbose_name_plural = _("Institutions")

    def __str__(self):
        return f"{self.name} ({self.code})"


class DepartmentType(models.TextChoices):
    ENGINEERING = 'ENG', _('Engineering & Technology')
    BASIC_SCIENCES = 'SCI', _('Basic Sciences (Physics/Chemistry/Math)')
    HUMANITIES = 'HUM', _('Humanities & Social Sciences')
    MANAGEMENT = 'MGT', _('Management & Business')
    ADMINISTRATION = 'ADM', _('Administration & Support')


class Department(models.Model):
    """
    Academic or administrative department (e.g. Computer Science & Engineering).
    """
    institution = models.ForeignKey(
        Institution,
        on_delete=models.CASCADE,
        related_name='departments'
    )
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=20, unique=True, help_text=_("Department code, e.g., CSE, ISE, ECE, ME"))
    department_type = models.CharField(
        max_length=10,
        choices=DepartmentType.choices,
        default=DepartmentType.ENGINEERING
    )
    established_year = models.PositiveIntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['code']
        verbose_name = _("Department")
        verbose_name_plural = _("Departments")

    def __str__(self):
        return f"{self.name} ({self.code})"


class DegreeLevel(models.TextChoices):
    UNDERGRADUATE = 'UG', _('Undergraduate (B.E. / B.Tech.)')
    POSTGRADUATE = 'PG', _('Postgraduate (M.Tech. / MCA / MBA)')
    DOCTORAL = 'PHD', _('Doctoral (Ph.D.)')


class Program(models.Model):
    """
    Degree-granting program (e.g., B.E. in Computer Science & Engineering).
    """
    department = models.ForeignKey(
        Department,
        on_delete=models.CASCADE,
        related_name='programs'
    )
    name = models.CharField(max_length=200)
    code = models.CharField(max_length=30, unique=True, help_text=_("Program code, e.g., BE-CSE, BE-ECE"))
    vtu_branch_code = models.CharField(
        max_length=15,
        blank=True,
        help_text=_("Official VTU branch code, e.g., EC, ME, CV, CS, EE, CI")
    )
    official_vtu_name = models.CharField(
        max_length=255,
        blank=True,
        help_text=_("Exact VTU programme/branch title from official documents")
    )
    vtu_stream = models.CharField(
        max_length=60,
        blank=True,
        help_text=_("VTU Engineering Stream, e.g., EEE Stream, Mechanical Stream, Civil Stream, CSE Stream")
    )
    degree_level = models.CharField(
        max_length=5,
        choices=DegreeLevel.choices,
        default=DegreeLevel.UNDERGRADUATE
    )
    duration_years = models.PositiveIntegerField(default=4)
    total_semesters = models.PositiveIntegerField(default=8)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['code']
        verbose_name = _("Academic Program")
        verbose_name_plural = _("Academic Programs")

    def __str__(self):
        return f"{self.name} [{self.code}]"


class AcademicYear(models.Model):
    """
    Academic Year session (e.g., 2024-2025).
    """
    name = models.CharField(
        max_length=20,
        unique=True,
        help_text=_("Academic year formatted as YYYY-YYYY, e.g. 2024-2025")
    )
    start_date = models.DateField()
    end_date = models.DateField()
    is_current = models.BooleanField(
        default=False,
        help_text=_("Marks this session as the active academic year.")
    )

    class Meta:
        ordering = ['-start_date']
        verbose_name = _("Academic Year")
        verbose_name_plural = _("Academic Years")

    def __str__(self):
        status = " (Current)" if self.is_current else ""
        return f"{self.name}{status}"

    def clean(self):
        if self.start_date and self.end_date and self.start_date >= self.end_date:
            raise ValidationError(_("End date must be strictly after start date."))

    def save(self, *args, **kwargs):
        if self.is_current:
            # Ensure only one academic year is marked current
            AcademicYear.objects.filter(is_current=True).exclude(pk=self.pk).update(is_current=False)
        super().save(*args, **kwargs)


class OutcomeFrameworkType(models.TextChoices):
    FRAMEWORK_12_PO = '12_PO', _('12 Program Outcomes (Pre-2025 Schemes)')
    FRAMEWORK_11_PO = '11_PO', _('11 Program Outcomes (2025 Scheme Onwards)')


class VerificationStatus(models.TextChoices):
    DRAFT = 'DRAFT', _('Draft / Pending Verification')
    VERIFIED = 'VERIFIED', _('Official Verified & Approved')
    SUPERSEDED = 'SUPERSEDED', _('Superseded Historical Regulation')


class AcademicRegulationScheme(models.Model):
    """
    Versioned VTU Scheme & Regulations.
    Strictly governs whether a scheme adheres to the 11-PO or 12-PO outcome framework.
    Retains source document metadata to prevent AI speculation of official regulations.
    """
    name = models.CharField(
        max_length=150,
        unique=True,
        help_text=_("e.g., VTU 2022 Scheme, VTU 2025 Scheme, VTU 2018 Scheme")
    )
    scheme_year = models.PositiveIntegerField(
        help_text=_("Base academic admission year for the scheme, e.g. 2022, 2025")
    )
    outcome_framework = models.CharField(
        max_length=10,
        choices=OutcomeFrameworkType.choices,
        help_text=_("Mandatory selection: 12 POs for pre-2025, 11 POs for 2025 onwards.")
    )
    total_credits_required = models.PositiveIntegerField(
        default=160,
        help_text=_("Standard total degree credits (e.g. 160 credits for 2022/2025 CBCS, 175 for 2018).")
    )
    min_passing_cgpa = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=Decimal('5.00'),
        help_text=_("Minimum CGPA required for degree award (5.00 in VTU 2022 Scheme; 4.00 in VTU 2025 Scheme).")
    )
    credit_framework = models.CharField(
        max_length=60,
        default="CBCS Contact Hours",
        help_text=_("Credit basis, e.g. 'CBCS Contact Hours' (2022) or 'NCrF (30 Notional Hours/Credit)' (2025).")
    )
    additional_skill_labs_required = models.PositiveSmallIntegerField(
        default=0,
        help_text=_("Mandatory additional offline Skill Labs before Sem VII (5 x 1-cr 30h labs in 2025 Scheme).")
    )
    aicte_activity_points_regular = models.PositiveSmallIntegerField(
        default=100,
        help_text=_("AICTE Activity Points required for 4-year regular students (100 regular / 75 lateral / 50 transfer).")
    )
    requires_ipcc_split_cie_pass = models.BooleanField(
        default=False,
        help_text=_("True in VTU 2025 Scheme: IPCC requires separate 40% min (10/25) in both Theory IA and Practical CIE.")
    )
    grading_system_summary = models.TextField(
        blank=True,
        default="VTU 10-point letter grading system (O, A+, A, B+, B, C, P, F) per official regulations."
    )

    # Official Source Verification Metadata (Mandatory per Section 5.4 & 14)
    source_document_title = models.CharField(
        max_length=255,
        help_text=_("Official title of VTU notification or syndicate approved regulation booklet.")
    )
    source_document_ref_no = models.CharField(
        max_length=150,
        blank=True,
        help_text=_("Official circular or gazette notification reference number.")
    )
    issuing_authority = models.CharField(
        max_length=200,
        default="Registrar / Academic Senate, Visvesvaraya Technological University, Belagavi"
    )
    verification_status = models.CharField(
        max_length=20,
        choices=VerificationStatus.choices,
        default=VerificationStatus.DRAFT
    )
    verified_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='verified_schemes',
        help_text=_("Authorized faculty or administrator who verified the document against official university circulars.")
    )
    verification_date = models.DateField(null=True, blank=True)
    verification_remarks = models.TextField(blank=True)

    is_active_for_admissions = models.BooleanField(
        default=True,
        help_text=_("Whether new cohorts can be admitted under this scheme.")
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-scheme_year', 'name']
        verbose_name = _("Academic Regulation Scheme")
        verbose_name_plural = _("Academic Regulation Schemes")

    def __str__(self):
        po_label = "11 POs" if self.outcome_framework == OutcomeFrameworkType.FRAMEWORK_11_PO else "12 POs"
        return f"{self.name} ({po_label}) - {self.get_verification_status_display()}"

    @property
    def po_count(self):
        return 11 if self.outcome_framework == OutcomeFrameworkType.FRAMEWORK_11_PO else 12

    def clean(self):
        # Strict validation rule: 2025 scheme onwards must use 11_PO, pre-2025 must use 12_PO
        if self.scheme_year >= 2025 and self.outcome_framework != OutcomeFrameworkType.FRAMEWORK_11_PO:
            raise ValidationError({
                'outcome_framework': _("VTU Schemes for 2025 onwards must be configured with the 11-PO framework.")
            })
        if self.scheme_year < 2025 and self.outcome_framework != OutcomeFrameworkType.FRAMEWORK_12_PO:
            raise ValidationError({
                'outcome_framework': _("VTU Schemes prior to 2025 must be configured with the 12-PO framework.")
            })


class Cohort(models.Model):
    """
    Specific student batch admitted to a program under a designated scheme.
    Crucial Rule: A cohort's regulation_scheme is preserved permanently.
    Never silently reassign old cohorts to new schemes.
    """
    program = models.ForeignKey(
        Program,
        on_delete=models.CASCADE,
        related_name='cohorts'
    )
    admission_academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name='cohorts'
    )
    name = models.CharField(
        max_length=150,
        help_text=_("e.g. BE-CSE 2022-2026 Batch")
    )
    regulation_scheme = models.ForeignKey(
        AcademicRegulationScheme,
        on_delete=models.PROTECT,
        related_name='cohorts',
        help_text=_("Permanent regulation scheme governing this cohort's degree & outcome calculations.")
    )
    intake_capacity = models.PositiveIntegerField(default=60)
    expected_graduation_year = models.PositiveIntegerField()
    is_active = models.BooleanField(
        default=True,
        help_text=_("Whether students in this cohort are currently enrolled and active.")
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-admission_academic_year__start_date', 'program__code']
        unique_together = ('program', 'admission_academic_year')
        verbose_name = _("Cohort (Batch)")
        verbose_name_plural = _("Cohorts (Batches)")

    def __str__(self):
        return f"{self.name} [{self.regulation_scheme.name}]"

    @property
    def outcome_framework(self):
        return self.regulation_scheme.outcome_framework

    @property
    def po_count(self):
        return self.regulation_scheme.po_count


class TermType(models.TextChoices):
    ODD = 'ODD', _('Odd Semester (August - January)')
    EVEN = 'EVEN', _('Even Semester (February - July)')


class Semester(models.Model):
    """
    Curricular semester stage within a program (e.g. 1st Semester to 8th Semester).
    """
    program = models.ForeignKey(
        Program,
        on_delete=models.CASCADE,
        related_name='semesters'
    )
    number = models.PositiveSmallIntegerField(
        help_text=_("Semester ordinal 1 through 8 (or total_semesters).")
    )
    name = models.CharField(max_length=50, help_text=_("e.g. 1st Semester, 5th Semester"))
    term = models.CharField(
        max_length=5,
        choices=TermType.choices,
        default=TermType.ODD
    )

    class Meta:
        ordering = ['program', 'number']
        unique_together = ('program', 'number')
        verbose_name = _("Semester")
        verbose_name_plural = _("Semesters")

    def __str__(self):
        return f"{self.program.code} - {self.name} ({self.get_term_display()})"


class Section(models.Model):
    """
    Physical classroom section for teaching and attendance (e.g. Section 'A').
    """
    cohort = models.ForeignKey(
        Cohort,
        on_delete=models.CASCADE,
        related_name='sections'
    )
    semester = models.ForeignKey(
        Semester,
        on_delete=models.CASCADE,
        related_name='sections'
    )
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name='sections'
    )
    name = models.CharField(
        max_length=10,
        help_text=_("Section identifier, e.g. 'A', 'B', 'C'")
    )
    max_capacity = models.PositiveIntegerField(default=60)
    room_number = models.CharField(max_length=50, blank=True)

    class Meta:
        ordering = ['cohort', 'name']
        unique_together = ('cohort', 'semester', 'academic_year', 'name')
        verbose_name = _("Class Section")
        verbose_name_plural = _("Class Sections")

    def __str__(self):
        return f"{self.cohort.name} - Sem {self.semester.number} - Sec {self.name}"
