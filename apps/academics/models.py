"""
Models for curriculum management, course catalogue, and course offerings.
Courses are explicitly linked to their VTU regulation scheme to prevent cross-scheme contamination.
"""

from django.db import models
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from apps.institution.models import Department, AcademicRegulationScheme, AcademicYear, Semester, Section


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


class Course(models.Model):
    """
    Standard course catalogue entry linked permanently to a specific VTU scheme.
    """
    code = models.CharField(
        max_length=20,
        help_text=_("Official VTU course code, e.g. 22CS51, 25CS101, BCS301")
    )
    title = models.CharField(
        max_length=200,
        help_text=_("Course title, e.g. Software Engineering & Project Management")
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
    credits = models.PositiveSmallIntegerField(
        default=3,
        help_text=_("Academic credits awarded upon passing (e.g. 4, 3, 2, 1)")
    )
    lecture_hours = models.PositiveSmallIntegerField(default=3, help_text=_("Lecture (L) hours per week"))
    tutorial_hours = models.PositiveSmallIntegerField(default=0, help_text=_("Tutorial (T) hours per week"))
    practical_hours = models.PositiveSmallIntegerField(default=0, help_text=_("Practical (P) hours per week"))

    total_cie_marks = models.PositiveIntegerField(
        default=50,
        help_text=_("Continuous Internal Evaluation maximum marks (standard 50)")
    )
    total_see_marks = models.PositiveIntegerField(
        default=50,
        help_text=_("Semester End Examination maximum marks (standard 50)")
    )
    total_marks = models.PositiveIntegerField(
        default=100,
        help_text=_("Total maximum course marks (standard 100)")
    )
    syllabus_summary = models.TextField(
        blank=True,
        help_text=_("Brief syllabus module breakdown and prerequisite topics.")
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
