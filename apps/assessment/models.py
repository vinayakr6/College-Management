"""
Models for Continuous Internal Evaluation (CIE), assessment components,
student marks recording, and configurable scheme-linked calculation policies.
"""

from decimal import Decimal
from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from apps.institution.models import AcademicRegulationScheme
from apps.academics.models import CourseOffering
from apps.students.models import StudentProfile


class TestAggregationRule(models.TextChoices):
    BEST_2_OF_3 = 'BEST_2_OF_3', _('Average of Best 2 of 3 IA Tests (VTU Standard)')
    ALL_TESTS_AVG = 'ALL_TESTS_AVG', _('Average of All Conducted Tests')
    WEIGHTED_SUM = 'WEIGHTED_SUM', _('Direct Proportional Weighted Sum')


class AssessmentSchemePolicy(models.Model):
    """
    Configurable and versioned calculation policy for Continuous Internal Evaluation (CIE).
    Under VTU regulations, CIE for theory courses is standard 50 marks:
    typically 30 marks for IA Tests and 20 marks for Alternate Assessment Tools (AAT).
    Minimum passing marks in CIE is 40% (20/50).
    """
    name = models.CharField(
        max_length=150,
        help_text=_("e.g. VTU 2022 Scheme CIE Policy (50 Marks: 30 Tests + 20 AAT, Min 20 to pass)")
    )
    scheme = models.ForeignKey(
        AcademicRegulationScheme,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assessment_policies',
        help_text=_("Governing VTU scheme, or blank for institutional default.")
    )
    effective_from = models.DateField(
        help_text=_("Date from which this assessment policy takes effect.")
    )
    max_cie_marks = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('50.00'),
        help_text=_("Maximum aggregate CIE marks (standard 50.00).")
    )
    min_cie_passing_marks = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('20.00'),
        help_text=_("Minimum CIE marks required to qualify for SEE examination (40% = 20.00).")
    )
    test_aggregation_rule = models.CharField(
        max_length=20,
        choices=TestAggregationRule.choices,
        default=TestAggregationRule.BEST_2_OF_3,
        help_text=_("Method used to aggregate internal test marks into the test score component.")
    )
    max_test_component_marks = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('30.00'),
        help_text=_("Maximum scaled marks allocated to Internal Assessment Tests.")
    )
    max_aat_component_marks = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('20.00'),
        help_text=_("Maximum scaled marks allocated to Alternate Assessment Tools / Assignments.")
    )
    version = models.PositiveSmallIntegerField(
        default=1,
        help_text=_("Policy version number for historical traceability.")
    )
    is_active = models.BooleanField(
        default=True,
        help_text=_("Active status for calculation lookups.")
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-effective_from', '-version']
        verbose_name = _("Assessment Scheme Policy")
        verbose_name_plural = _("Assessment Scheme Policies")

    def __str__(self):
        scheme_tag = f" [{self.scheme.name}]" if self.scheme else " [Institutional Default]"
        return f"{self.name} (Max CIE: {self.max_cie_marks}, Min Pass: {self.min_cie_passing_marks}){scheme_tag}"

    def clean(self):
        if self.min_cie_passing_marks > self.max_cie_marks:
            raise ValidationError({
                'min_cie_passing_marks': _("Minimum passing marks cannot exceed maximum CIE marks.")
            })
        if self.max_test_component_marks + self.max_aat_component_marks != self.max_cie_marks:
            raise ValidationError({
                'max_cie_marks': _("Sum of test component and AAT component must equal max CIE marks.")
            })

    def calculate_cie_scores(self, test_marks_list, aat_marks_list):
        """
        Calculates tests_scaled, aat_scaled, total_cie, and passing status.
        test_marks_list: list of (marks_obtained, max_marks) tuples for tests
        aat_marks_list: list of (marks_obtained, max_marks) tuples for AAT/assignments
        """
        # 1. Process Internal Tests
        scaled_test_scores = []
        for marks, max_m in test_marks_list:
            if marks is not None and max_m > 0:
                # normalize to percentage of this test
                scaled_test_scores.append(float(marks) / float(max_m))
            else:
                scaled_test_scores.append(0.0)

        if not scaled_test_scores:
            tests_scaled = Decimal('0.00')
        elif self.test_aggregation_rule == TestAggregationRule.BEST_2_OF_3:
            # Sort descending and take top 2 (or all if < 2)
            top_tests = sorted(scaled_test_scores, reverse=True)[:2]
            avg_fraction = sum(top_tests) / len(top_tests) if top_tests else 0.0
            tests_scaled = Decimal(str(round(avg_fraction * float(self.max_test_component_marks), 2)))
        elif self.test_aggregation_rule == TestAggregationRule.ALL_TESTS_AVG:
            avg_fraction = sum(scaled_test_scores) / len(scaled_test_scores)
            tests_scaled = Decimal(str(round(avg_fraction * float(self.max_test_component_marks), 2)))
        else:
            avg_fraction = sum(scaled_test_scores) / len(scaled_test_scores)
            tests_scaled = Decimal(str(round(avg_fraction * float(self.max_test_component_marks), 2)))

        # Cap tests scaled at max
        tests_scaled = min(tests_scaled, self.max_test_component_marks)

        # 2. Process AAT / Assignments
        scaled_aat_scores = []
        for marks, max_m in aat_marks_list:
            if marks is not None and max_m > 0:
                scaled_aat_scores.append(float(marks) / float(max_m))
            else:
                scaled_aat_scores.append(0.0)

        if not scaled_aat_scores:
            aat_scaled = Decimal('0.00')
        else:
            avg_aat_fraction = sum(scaled_aat_scores) / len(scaled_aat_scores)
            aat_scaled = Decimal(str(round(avg_aat_fraction * float(self.max_aat_component_marks), 2)))

        aat_scaled = min(aat_scaled, self.max_aat_component_marks)

        # 3. Total CIE
        total_cie = round(tests_scaled + aat_scaled, 2)
        is_passed = total_cie >= self.min_cie_passing_marks

        return tests_scaled, aat_scaled, total_cie, is_passed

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
            name="Default VTU 50-Mark Assessment Policy",
            max_cie_marks=Decimal('50.00'),
            min_cie_passing_marks=Decimal('20.00'),
            test_aggregation_rule=TestAggregationRule.BEST_2_OF_3,
            max_test_component_marks=Decimal('30.00'),
            max_aat_component_marks=Decimal('20.00'),
            effective_from=models.functions.Now(),
            is_active=True
        )


class ComponentType(models.TextChoices):
    INTERNAL_TEST = 'TEST', _('Internal Assessment Test (Theory)')
    ASSIGNMENT_AAT = 'AAT', _('Alternate Assessment Tool (AAT) / Assignment')
    LAB_CONTINUOUS = 'LAB', _('Laboratory Continuous Assessment')
    SEMINAR_PROJECT = 'PROJ', _('Mini-Project / Course Seminar')


class AssessmentComponent(models.Model):
    """
    Specific assessment activity configured for a CourseOffering.
    e.g. IA-1 (Max: 50, Theory Test), IA-2, IA-3, Assignment 1, Quiz 1.
    """
    course_offering = models.ForeignKey(
        CourseOffering,
        on_delete=models.CASCADE,
        related_name='assessment_components'
    )
    name = models.CharField(
        max_length=150,
        help_text=_("e.g. Internal Assessment Test 1 (IA-1), Assignment 1 (AAT-1)")
    )
    component_type = models.CharField(
        max_length=10,
        choices=ComponentType.choices,
        default=ComponentType.INTERNAL_TEST
    )
    max_marks = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('50.00'),
        help_text=_("Maximum achievable marks on this assessment paper.")
    )
    weightage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('1.00'),
        help_text=_("Weight multiplier for aggregation.")
    )
    conducted_date = models.DateField(
        null=True,
        blank=True,
        help_text=_("Date this test or assignment was administered.")
    )
    is_locked = models.BooleanField(
        default=False,
        help_text=_("Locked components cannot have their marks modified without HOD authorization.")
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['course_offering', 'component_type', 'conducted_date', 'id']
        verbose_name = _("Assessment Component")
        verbose_name_plural = _("Assessment Components")

    def __str__(self):
        return f"{self.course_offering.course.code} - {self.name} (Max: {self.max_marks})"

    @property
    def total_entries(self):
        return self.student_marks.count()

    @property
    def average_marks(self):
        marks = [m.marks_obtained for m in self.student_marks.filter(is_absent=False, marks_obtained__isnull=False)]
        if not marks:
            return 0.0
        return round(float(sum(marks)) / len(marks), 2)


class StudentAssessmentMark(models.Model):
    """
    Marks obtained by an enrolled student in an AssessmentComponent.
    """
    assessment_component = models.ForeignKey(
        AssessmentComponent,
        on_delete=models.CASCADE,
        related_name='student_marks'
    )
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.PROTECT,
        related_name='assessment_marks'
    )
    marks_obtained = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text=_("Marks obtained by the student. Blank or 0 if absent.")
    )
    is_absent = models.BooleanField(
        default=False,
        help_text=_("Flag indicating student was officially absent during this assessment.")
    )
    remarks = models.CharField(max_length=200, blank=True)
    entered_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='entered_assessment_marks'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['student__usn']
        unique_together = ('assessment_component', 'student')
        verbose_name = _("Student Assessment Mark")
        verbose_name_plural = _("Student Assessment Marks")

    def __str__(self):
        status = "AB" if self.is_absent else f"{self.marks_obtained}/{self.assessment_component.max_marks}"
        return f"{self.student.usn} - {self.assessment_component.name}: {status}"

    def clean(self):
        if self.is_absent:
            if self.marks_obtained not in [None, Decimal('0.00'), Decimal('0')]:
                raise ValidationError({
                    'marks_obtained': _("Absent students cannot have non-zero marks.")
                })
        elif self.marks_obtained is not None:
            if self.marks_obtained < Decimal('0.00'):
                raise ValidationError({
                    'marks_obtained': _("Marks cannot be negative.")
                })
            if self.marks_obtained > self.assessment_component.max_marks:
                raise ValidationError({
                    'marks_obtained': _(f"Marks obtained ({self.marks_obtained}) cannot exceed maximum marks ({self.assessment_component.max_marks}).")
                })


class CIEStatus(models.TextChoices):
    DRAFT = 'DRAFT', _('Draft (Under Computation)')
    SUBMITTED = 'SUBMITTED', _('Submitted to HOD')
    APPROVED = 'APPROVED', _('Approved by HOD')
    FROZEN = 'FROZEN', _('Frozen for Examination')


class CourseCIEConsolidation(models.Model):
    """
    Consolidated and frozen Continuous Internal Evaluation (CIE) record
    for a student in a course offering, evaluated using the applicable policy.
    """
    course_offering = models.ForeignKey(
        CourseOffering,
        on_delete=models.PROTECT,
        related_name='cie_records'
    )
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.PROTECT,
        related_name='cie_records'
    )
    policy = models.ForeignKey(
        AssessmentSchemePolicy,
        on_delete=models.PROTECT,
        related_name='cie_consolidations'
    )
    tests_scaled_mark = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text=_("Scaled mark for internal tests (e.g. out of 30).")
    )
    aat_scaled_mark = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text=_("Scaled mark for assignments / AAT (e.g. out of 20).")
    )
    total_cie_mark = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text=_("Total final CIE mark (e.g. out of 50).")
    )
    is_eligible_for_see = models.BooleanField(
        default=False,
        help_text=_("Whether the student has cleared CIE minimum threshold to appear for SEE.")
    )
    status = models.CharField(
        max_length=15,
        choices=CIEStatus.choices,
        default=CIEStatus.DRAFT
    )
    submitted_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='submitted_cie_records'
    )
    approved_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='approved_cie_records'
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['student__usn']
        unique_together = ('course_offering', 'student')
        verbose_name = _("Course CIE Consolidation")
        verbose_name_plural = _("Course CIE Consolidations")

    def __str__(self):
        return f"{self.student.usn} - {self.course_offering.course.code}: CIE {self.total_cie_mark}/{self.policy.max_cie_marks} [{self.get_status_display()}]"
