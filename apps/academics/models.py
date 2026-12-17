"""
Models for curriculum management, course catalogue, and course offerings.
Courses are explicitly linked to their VTU regulation scheme to prevent cross-scheme contamination,
while common/shared courses maintain a single canonical Course definition mapped to branches and
semesters via ProgramCurriculumCourse.
"""

from django.db import models
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from apps.institution.models import (
    Department, Program, AcademicRegulationScheme, AcademicYear, Semester, Section
)


class CourseType(models.TextChoices):
    PCC = 'PCC', _('Program Core Course (Theory)')
    IPCC = 'IPCC', _('Integrated Professional Core Course (Theory + Lab)')
    PEC = 'PEC', _('Program Elective Course')
    OEC = 'OEC', _('Open Elective Course')
    ESC = 'ESC', _('Engineering Science Course')
    PCC_LAB = 'LAB', _('Professional Core Laboratory')
    AEC = 'AEC', _('Ability Enhancement / Skill Development Course')
    PROJ = 'PROJ', _('Project Work / Seminar / Internship')
    MC = 'MC', _('Mandatory Non-Credit Course')
    ASC = 'ASC', _('Applied Science Course')
    BSC = 'BSC', _('Basic Science Course')
    ETC = 'ETC', _('Emerging Technology Course')
    PLC = 'PLC', _('Programming Language Course')
    PSC = 'PSC', _('Programme Specific Course')
    PSCL = 'PSCL', _('Programme Specific Course Lab')
    HSMC = 'HSMC', _('Humanities, Social Sciences & Management')
    UHV = 'UHV', _('Universal Human Values Course')
    SDC = 'SDC', _('Skill Development Course')
    NCMC = 'NCMC', _('Non-Credit Mandatory Course (PP/NP)')
    INT = 'INT', _('Internship / Industrial Training')


class CurriculumCycle(models.TextChoices):
    ALL = 'ALL', _('All Students / Regular Progression')
    PHYSICS = 'PHY', _('Physics Cycle (Sem I / II)')
    CHEMISTRY = 'CHEM', _('Chemistry Cycle (Sem I / II)')
    SCHEME_A = 'SCH_A', _('Scheme A (Regular Sem VII / VIII)')
    SCHEME_B = 'SCH_B', _('Scheme B (Two-Semester Internship Track)')


class Course(models.Model):
    """
    Standard course catalogue entry linked permanently to a specific VTU scheme.
    Common courses (e.g. Sem I-II Math/Physics/Chemistry/AI or shared CSE/CI core)
    are stored once per scheme and linked to applicable programs via ProgramCurriculumCourse.
    """
    code = models.CharField(
        max_length=40,
        help_text=_("Official VTU course code, e.g. BMATEC301, 1BMATEC301, 22CS51")
    )
    title = models.CharField(
        max_length=300,
        help_text=_("Official VTU course title")
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.CASCADE,
        related_name='courses'
    )
    scheme = models.ForeignKey(
        AcademicRegulationScheme,
        on_delete=models.PROTECT,
        related_name='courses',
        help_text=_("Regulation scheme governing this course's syllabus, outcomes, and assessment pattern.")
    )
    course_type = models.CharField(
        max_length=10,
        choices=CourseType.choices,
        default=CourseType.PCC
    )
    is_common_course = models.BooleanField(
        default=False,
        help_text=_("True when shared across multiple branches/streams within the governing scheme.")
    )
    vtu_stream_scope = models.CharField(
        max_length=120,
        blank=True,
        help_text=_("Stream/branch scope from official syllabus, e.g. All Branches, CSE Stream (CS/CI), EEE Stream")
    )
    vtu_category_label = models.CharField(
        max_length=40,
        blank=True,
        help_text=_("Verbatim category code in official VTU scheme table, e.g. ASC(IC), IPCC, PCCL, SDC, NCMC")
    )
    credits = models.PositiveSmallIntegerField(
        default=3,
        help_text=_("Academic credits awarded upon passing (0 for NCMC PP/NP courses)")
    )
    lecture_hours = models.PositiveSmallIntegerField(default=3, help_text=_("Lecture (L) hours per week"))
    tutorial_hours = models.PositiveSmallIntegerField(default=0, help_text=_("Tutorial (T) hours per week"))
    practical_hours = models.PositiveSmallIntegerField(default=0, help_text=_("Practical (P) hours per week"))
    pedagogy_hours = models.CharField(
        max_length=150,
        blank=True,
        help_text=_("Total teaching / NCrF learning hours reported in VTU document, e.g. 42+0+28+50=120 TH/S")
    )
    exam_hours = models.CharField(
        max_length=30,
        blank=True,
        help_text=_("SEE exam duration per VTU PDF, e.g. 03, 02, 01, or --")
    )
    exam_type = models.CharField(
        max_length=80,
        blank=True,
        help_text=_("Examination mode, e.g. Theory, Practical, Theory/Practical, Online, CIE Only")
    )

    total_cie_marks = models.PositiveIntegerField(
        default=50,
        help_text=_("Continuous Internal Evaluation maximum marks (standard 50)")
    )
    total_see_marks = models.PositiveIntegerField(
        default=50,
        help_text=_("Semester End Examination maximum marks (standard 50; 0 for CIE-only NCMC)")
    )
    total_marks = models.PositiveIntegerField(
        default=100,
        help_text=_("Total maximum course marks (standard 100)")
    )
    syllabus_summary = models.TextField(
        blank=True,
        help_text=_("Brief syllabus module breakdown and prerequisite topics.")
    )
    prerequisites = models.TextField(
        blank=True,
        help_text=_("Explicit prerequisites from official VTU syllabus PDF, or blank if not specified.")
    )
    course_objectives = models.TextField(
        blank=True,
        help_text=_("Course learning objectives from the official syllabus document.")
    )
    syllabus_modules = models.JSONField(
        default=list,
        blank=True,
        help_text=_("Structured unit/module breakdown extracted from the official VTU syllabus PDF.")
    )
    practical_details = models.TextField(
        blank=True,
        help_text=_("Laboratory experiments / practical components specified in the syllabus.")
    )
    textbooks = models.JSONField(
        default=list,
        blank=True,
        help_text=_("Prescribed textbooks from the official VTU syllabus.")
    )
    reference_books = models.JSONField(
        default=list,
        blank=True,
        help_text=_("Reference books from the official VTU syllabus.")
    )
    web_resources = models.TextField(
        blank=True,
        help_text=_("Official web links / NPTEL / VTU e-Learning references.")
    )
    assessment_pattern = models.TextField(
        blank=True,
        help_text=_("CIE/SEE evaluation details and passing criteria from official VTU documents.")
    )
    source_document = models.CharField(
        max_length=255,
        blank=True,
        help_text=_("Source VTU file path under docs/academic_sources/VTU/.")
    )
    source_page_range = models.CharField(
        max_length=50,
        blank=True,
        help_text=_("PDF page span in source document, e.g. pp. 1-5.")
    )
    is_withdrawn = models.BooleanField(
        default=False,
        help_text=_("True if officially withdrawn by VTU circular (e.g., BME657C per Circular 6140).")
    )
    source_notes = models.TextField(
        blank=True,
        help_text=_("Circular amendments, portal typo annotations, or verification warnings.")
    )
    is_active = models.BooleanField(
        default=True,
        help_text=_("Whether this course is currently active for teaching.")
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['scheme', 'code']
        unique_together = ('code', 'scheme')
        verbose_name = _("Course Catalogue Entry")
        verbose_name_plural = _("Course Catalogue")

    def __str__(self):
        return f"{self.code}: {self.title} [{self.scheme.name}]"

    def clean(self):
        if self.total_cie_marks + self.total_see_marks != self.total_marks:
            raise ValidationError({
                'total_marks': _("Total marks must equal the sum of CIE marks and SEE marks.")
            })

    @property
    def ltpc_format(self):
        return f"{self.lecture_hours}-{self.tutorial_hours}-{self.practical_hours} ({self.credits} Credits)"

    @property
    def outcome_framework(self):
        return self.scheme.outcome_framework

    @property
    def po_count(self):
        return self.scheme.po_count


class ProgramCurriculumCourse(models.Model):
    """
    Maps a canonical Course to an academic Program, Regulation Scheme, and Semester without
    duplicating shared/common Course definitions across engineering branches.
    """
    program = models.ForeignKey(
        Program,
        on_delete=models.CASCADE,
        related_name='curriculum_courses'
    )
    scheme = models.ForeignKey(
        AcademicRegulationScheme,
        on_delete=models.PROTECT,
        related_name='curriculum_entries'
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name='program_mappings'
    )
    semester_number = models.PositiveSmallIntegerField(
        help_text=_("Curriculum semester ordinal (1 through 8)")
    )
    cycle = models.CharField(
        max_length=10,
        choices=CurriculumCycle.choices,
        default=CurriculumCycle.ALL,
        help_text=_("Cycle/Track applicability (Physics/Chemistry cycle in Sem I-II; Scheme A/B in Sem VII-VIII).")
    )
    slot_label = models.CharField(
        max_length=40,
        blank=True,
        help_text=_("Scheme table slot number or group label, e.g. 1, 2, PEC-I, OEC-II, NCMC")
    )
    course_category = models.CharField(
        max_length=40,
        blank=True,
        help_text=_("Category specified in that branch's scheme sheet, e.g. ASC/PCC, IPCC, PCC, SDC")
    )
    scheme_credits = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text=_("Branch-specific scheme credits if distinct from default Course.credits")
    )
    scheme_ltp = models.CharField(
        max_length=40,
        blank=True,
        help_text=_("Teaching/learning hours format printed in that branch's scheme sheet")
    )
    is_mandatory = models.BooleanField(
        default=True,
        help_text=_("True for core/mandatory courses; False for elective basket options (PEC/OEC/ESC/AEC).")
    )
    elective_group = models.CharField(
        max_length=60,
        blank=True,
        help_text=_("Elective family identifier when part of a choice basket, e.g. 1BECL307x, BEC613x")
    )
    has_published_syllabus = models.BooleanField(
        default=True,
        help_text=_("False for scheme-prescribed slots whose individual VTU syllabus PDF is not yet published.")
    )
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['scheme__scheme_year', 'program__code', 'semester_number', 'cycle', 'slot_label', 'course__code']
        unique_together = ('program', 'scheme', 'semester_number', 'course', 'cycle')
        verbose_name = _("Program Curriculum Mapping")
        verbose_name_plural = _("Program Curriculum Mappings")

    def __str__(self):
        return f"{self.program.code} [{self.scheme.name}] Sem {self.semester_number}: {self.course.code}"

    def clean(self):
        super().clean()
        if self.course_id and self.scheme_id and self.course.scheme_id != self.scheme_id:
            raise ValidationError({
                'course': _("ProgramCurriculumCourse scheme must strictly match the mapped Course's regulation scheme.")
            })
        if self.semester_number < 1 or self.semester_number > self.program.total_semesters:
            raise ValidationError({
                'semester_number': _("Semester number must lie within the program's total semesters.")
            })

    @property
    def effective_credits(self):
        return self.scheme_credits if self.scheme_credits is not None else self.course.credits


class MOOCElectiveOption(models.Model):
    """
    Official 8th-Semester NPTEL/SWAYAM Online Elective Catalog imported from VTU Excel sheets
    (preserving titles and portal URLs without fabricating VTU course codes).
    """
    scheme = models.ForeignKey(
        AcademicRegulationScheme,
        on_delete=models.CASCADE,
        related_name='mooc_electives'
    )
    program = models.ForeignKey(
        Program,
        on_delete=models.CASCADE,
        related_name='mooc_electives'
    )
    semester_number = models.PositiveSmallIntegerField(default=8)
    elective_slot = models.CharField(max_length=40, default='OEC / PEC (Online)')
    course_title = models.CharField(max_length=300)
    sme_name = models.CharField(max_length=150, blank=True, help_text=_("SME / Department discipline listed in VTU sheet"))
    platform = models.CharField(max_length=50, default='NPTEL')
    duration_weeks = models.CharField(max_length=40, blank=True)
    credits = models.PositiveSmallIntegerField(default=3)
    fee_type = models.CharField(max_length=40, blank=True)
    course_url = models.CharField(max_length=500, blank=True)
    source_file = models.CharField(max_length=120, blank=True)

    class Meta:
        ordering = ['scheme', 'program', 'semester_number', 'course_title']
        unique_together = ('scheme', 'program', 'semester_number', 'course_title', 'duration_weeks')
        verbose_name = _("8th-Sem MOOC / NPTEL Elective Option")
        verbose_name_plural = _("8th-Sem MOOC / NPTEL Elective Options")

    def __str__(self):
        return f"{self.program.code} Sem {self.semester_number} MOOC: {self.course_title}"


class CourseOffering(models.Model):
    """
    Instance of a Course offered in a specific Academic Year, Semester, and Section.
    """
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name='offerings'
    )
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name='course_offerings'
    )
    semester = models.ForeignKey(
        Semester,
        on_delete=models.PROTECT,
        related_name='course_offerings'
    )
    section = models.ForeignKey(
        Section,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='course_offerings',
        help_text=_("Class section taking this offering. Leave blank if shared across all sections.")
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-academic_year__start_date', 'semester__number', 'course__code']
        unique_together = ('course', 'academic_year', 'semester', 'section')
        verbose_name = _("Course Offering")
        verbose_name_plural = _("Course Offerings")

    def __str__(self):
        sec_str = f" - Sec {self.section.name}" if self.section else ""
        return f"{self.course.code} ({self.academic_year.name}, Sem {self.semester.number}{sec_str})"
