"""
Models for Semester End Examinations (SEE), moderation workflows,
versioned grading calculations, result publication states, and immutable revision logs.
"""

from decimal import Decimal
from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from apps.institution.models import AcademicYear, AcademicRegulationScheme
from apps.academics.models import CourseOffering
from apps.students.models import StudentProfile
from apps.assessment.models import CourseCIEConsolidation


class ExamType(models.TextChoices):
    REGULAR = 'REGULAR', _('Regular Semester End Examination (SEE)')
    SUPPLEMENTARY = 'SUPPLEMENTARY', _('Supplementary / Backlog Examination')
    FAST_TRACK = 'FAST_TRACK', _('Fast-Track / Summer Examination')


class ExaminationSession(models.Model):
    """
    Official institutional or university examination term session.
    """
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name='examination_sessions'
    )
    name = models.CharField(
        max_length=150,
        help_text=_("e.g. VTU Odd Semester Examinations - January/February 2025")
    )
    session_code = models.CharField(
        max_length=50,
        unique=True,
        help_text=_("Unique identifier e.g. VTU-2024-ODD-REG")
    )
    exam_type = models.CharField(
        max_length=20,
        choices=ExamType.choices,
        default=ExamType.REGULAR
    )
    start_date = models.DateField()
    end_date = models.DateField()
    is_active = models.BooleanField(
        default=True,
        help_text=_("Whether this exam session is currently open for valuation/results processing.")
    )
    is_results_published = models.BooleanField(
        default=False,
        help_text=_("Whether results for this session have been officially published.")
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-start_date', 'session_code']
        verbose_name = _("Examination Session")
        verbose_name_plural = _("Examination Sessions")

    def __str__(self):
        return f"{self.name} ({self.session_code})"

    def clean(self):
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValidationError({
                'end_date': _("End date cannot be earlier than start date.")
            })


class GradingPolicy(models.Model):
    """
    Configurable and versioned letter grading rules linked to VTU regulation schemes.
    Standard VTU 10-point scale:
    O (10): >= 90%, A+ (9): >= 80%, A (8): >= 70%, B+ (7): >= 60%,
    B (6): >= 55%, C (5): >= 50%, P (4): >= 40%, F (0): < 40%.
    Passing condition: >= 35% in SEE and >= 40% aggregate.
    """
    name = models.CharField(
        max_length=150,
        help_text=_("e.g. VTU 10-Point Absolute Grading Policy (2022/2025 Schemes)")
    )
    scheme = models.ForeignKey(
        AcademicRegulationScheme,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='grading_policies',
        help_text=_("Regulation scheme this grading policy applies to, or blank for global.")
    )
    effective_from = models.DateField()
    min_see_passing_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('35.00'),
        help_text=_("Minimum percentage required in SEE paper alone to pass (VTU standard 35.00%).")
    )
    min_total_passing_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('40.00'),
        help_text=_("Minimum aggregate (CIE + SEE) percentage required to pass course (VTU standard 40.00%).")
    )
    version = models.PositiveSmallIntegerField(
        default=1,
        help_text=_("Grading policy version.")
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-effective_from', '-version']
        verbose_name = _("Grading Policy")
        verbose_name_plural = _("Grading Policies")

    def __str__(self):
        scheme_tag = f" [{self.scheme.name}]" if self.scheme else " [Global Standard]"
        return f"{self.name} (Min SEE: {self.min_see_passing_percentage}%, Min Total: {self.min_total_passing_percentage}%){scheme_tag}"

    def calculate_grade(self, cie_marks, see_marks, max_cie, max_see, course_credits,
                        is_absent=False, is_detained_attendance=False, is_detained_cie=False):
        """
        Calculates letter grade, grade points, result status, and credits earned.
        Returns tuple: (letter_grade, grade_point, result_status, credits_earned).
        """
        if is_detained_attendance:
            return ('NE', 0, 'DETAINED_ATTENDANCE', 0)
        if is_detained_cie:
            return ('NE', 0, 'DETAINED_CIE', 0)
        if is_absent:
            return ('AB', 0, 'ABSENT', 0)

        cie_val = float(cie_marks or 0.0)
        see_val = float(see_marks or 0.0)
        max_cie_val = float(max_cie or 50.0)
        max_see_val = float(max_see or 50.0)
        total_max = max_cie_val + max_see_val

        total_marks = cie_val + see_val
        total_pct = (total_marks / total_max) * 100.0 if total_max > 0 else 0.0
        see_pct = (see_val / max_see_val) * 100.0 if max_see_val > 0 else 0.0

        # Check passing criteria
        if see_pct < float(self.min_see_passing_percentage) or total_pct < float(self.min_total_passing_percentage):
            return ('F', 0, 'FAIL', 0)

        # 10-Point VTU Absolute Grading Scale
        if total_pct >= 90.0:
            return ('O', 10, 'PASS', course_credits)
        elif total_pct >= 80.0:
            return ('A+', 9, 'PASS', course_credits)
        elif total_pct >= 70.0:
            return ('A', 8, 'PASS', course_credits)
        elif total_pct >= 60.0:
            return ('B+', 7, 'PASS', course_credits)
        elif total_pct >= 55.0:
            return ('B', 6, 'PASS', course_credits)
        elif total_pct >= 50.0:
            return ('C', 5, 'PASS', course_credits)
        else:
            return ('P', 4, 'PASS', course_credits)

    @classmethod
    def get_policy_for_scheme(cls, scheme=None):
        if scheme:
            p = cls.objects.filter(scheme=scheme, is_active=True).first()
            if p:
                return p
        p = cls.objects.filter(scheme__isnull=True, is_active=True).first()
        if p:
            return p
        return cls(
            name="Default VTU 10-Point Grading Policy",
            min_see_passing_percentage=Decimal('35.00'),
            min_total_passing_percentage=Decimal('40.00'),
            effective_from=models.functions.Now(),
            is_active=True
        )


class ResultPublicationState(models.TextChoices):
    DRAFT = 'DRAFT', _('Draft (Initial Marks Entry)')
    SUBMITTED = 'SUBMITTED', _('Submitted for Moderation')
    MODERATED = 'MODERATED', _('Moderation Applied')
    APPROVED = 'APPROVED', _('Approved by Exam Cell & Principal')
    PUBLISHED = 'PUBLISHED', _('Officially Published to Students')
    LOCKED = 'LOCKED', _('Archived & Permanently Locked')


class ResultStatus(models.TextChoices):
    PASS = 'PASS', _('Pass')
    FAIL = 'FAIL', _('Fail')
    ABSENT = 'ABSENT', _('Absent')
    DETAINED_ATTENDANCE = 'DETAINED_ATTENDANCE', _('Not Eligible (Attendance Detained)')
    DETAINED_CIE = 'DETAINED_CIE', _('Not Eligible (CIE Shortage Detained)')
    WITHHELD = 'WITHHELD', _('Result Withheld')


class CourseExamResult(models.Model):
    """
    Comprehensive result record for a student in a course offering for an exam session.
    Preserves versioning history, moderation notes, and publication states.
    Never silently overwrites approved results.
    """
    examination = models.ForeignKey(
        ExaminationSession,
        on_delete=models.PROTECT,
        related_name='exam_results'
    )
    course_offering = models.ForeignKey(
        CourseOffering,
        on_delete=models.PROTECT,
        related_name='exam_results'
    )
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.PROTECT,
        related_name='exam_results'
    )
    cie_consolidation = models.ForeignKey(
        CourseCIEConsolidation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='exam_results'
    )
    cie_marks = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text=_("Continuous Internal Evaluation marks (standard 50).")
    )
    see_raw_marks = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text=_("Raw SEE paper marks (e.g. out of 100).")
    )
    see_scaled_marks = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text=_("Scaled SEE marks (e.g. out of 50).")
    )
    moderation_marks = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text=_("Moderation / grace adjustment approved by examination committee.")
    )
    total_marks = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text=_("Consolidated course marks = CIE + Scaled SEE + Moderation.")
    )
    letter_grade = models.CharField(
        max_length=5,
        blank=True,
        help_text=_("VTU Letter Grade: O, A+, A, B+, B, C, P, F, NE, AB.")
    )
    grade_point = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text=_("Grade point on 10-point scale (0-10).")
    )
    credits_earned = models.PositiveSmallIntegerField(
        default=0,
        help_text=_("Academic credits awarded on passing.")
    )
    result_status = models.CharField(
        max_length=25,
        choices=ResultStatus.choices,
        default=ResultStatus.FAIL
    )
    status = models.CharField(
        max_length=20,
        choices=ResultPublicationState.choices,
        default=ResultPublicationState.DRAFT
    )
    version = models.PositiveSmallIntegerField(
        default=1,
        help_text=_("Result revision version (increments on approved re-evaluation).")
    )
    is_latest = models.BooleanField(
        default=True,
        help_text=_("True for the currently active version.")
    )
    entered_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='entered_exam_results'
    )
    moderated_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='moderated_exam_results'
    )
    moderation_remarks = models.TextField(blank=True)
    approved_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='approved_exam_results'
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['student__usn', '-version']
        unique_together = ('examination', 'course_offering', 'student', 'version')
        verbose_name = _("Course Examination Result")
        verbose_name_plural = _("Course Examination Results")

    def __str__(self):
        return f"{self.student.usn} - {self.course_offering.course.code}: {self.total_marks}/100 [{self.letter_grade}] (v{self.version}, {self.get_status_display()})"


class ResultRevisionLog(models.Model):
    """
    Immutable audit log created whenever an approved or published examination result
    is moderated, re-evaluated, or revised.
    """
    result = models.ForeignKey(
        CourseExamResult,
        on_delete=models.CASCADE,
        related_name='revision_logs'
    )
    previous_version = models.PositiveSmallIntegerField()
    new_version = models.PositiveSmallIntegerField()
    old_total_marks = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    new_total_marks = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    old_grade = models.CharField(max_length=5, blank=True)
    new_grade = models.CharField(max_length=5, blank=True)
    reason = models.TextField(help_text=_("Documented reason for revision/re-evaluation."))
    authorized_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='authorized_result_revisions'
    )
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']
        verbose_name = _("Result Revision Log")
        verbose_name_plural = _("Result Revision Logs")

    def __str__(self):
        return f"Revision for {self.result.student.usn} (v{self.previous_version} -> v{self.new_version}) by {self.authorized_by.username}"
