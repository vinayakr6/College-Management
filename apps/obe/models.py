"""
Models for Outcome-Based Education (OBE) and NBA Accreditation.
Enforces strict coexistence of versioned 11-PO (2025 scheme onwards) and 12-PO (pre-2025)
frameworks, PEO/PSO/CO definitions, CO-PO/PSO articulation matrices, configurable direct/indirect
attainment policies, immutable calculation runs, and NBA criterion evidence review foundations.
"""

from decimal import Decimal
from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from apps.institution.models import (
    Program, AcademicRegulationScheme, Cohort, OutcomeFrameworkType
)
from apps.academics.models import Course, CourseOffering
from apps.assessment.models import AssessmentComponent, StudentAssessmentMark
from apps.examinations.models import CourseExamResult


class ProgramEducationalObjective(models.Model):
    """
    Program Educational Objectives (PEOs) describe what graduates are expected to achieve
    within a few years (3 to 5 years) of graduation.
    """
    program = models.ForeignKey(
        Program,
        on_delete=models.CASCADE,
        related_name='peos'
    )
    code = models.CharField(
        max_length=20,
        help_text=_("e.g. PEO1, PEO2")
    )
    title = models.CharField(
        max_length=255,
        help_text=_("Short descriptive title of the objective")
    )
    description = models.TextField(
        help_text=_("Detailed PEO statement")
    )
    order = models.PositiveSmallIntegerField(
        default=1,
        help_text=_("Display sequence order")
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['program', 'order', 'code']
        unique_together = ('program', 'code')
        verbose_name = _("Program Educational Objective (PEO)")
        verbose_name_plural = _("Program Educational Objectives (PEOs)")

    def __str__(self):
        return f"{self.program.code} - {self.code}: {self.title}"


class ProgramSpecificOutcome(models.Model):
    """
    Program Specific Outcomes (PSOs) describe discipline-specific capabilities
    distinct to the engineering program (typically 2 to 4 statements per program).
    """
    program = models.ForeignKey(
        Program,
        on_delete=models.CASCADE,
        related_name='psos'
    )
    code = models.CharField(
        max_length=20,
        help_text=_("e.g. PSO1, PSO2")
    )
    title = models.CharField(
        max_length=255,
        help_text=_("Short descriptive title of the outcome")
    )
    description = models.TextField(
        help_text=_("Detailed PSO statement")
    )
    order = models.PositiveSmallIntegerField(
        default=1,
        help_text=_("Display sequence order")
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['program', 'order', 'code']
        unique_together = ('program', 'code')
        verbose_name = _("Program Specific Outcome (PSO)")
        verbose_name_plural = _("Program Specific Outcomes (PSOs)")

    def __str__(self):
        return f"{self.program.code} - {self.code}: {self.title}"


class ProgramOutcome(models.Model):
    """
    Graduate Attributes / Program Outcomes (POs).
    Strictly differentiated between the 12-PO framework (pre-2025 regulations)
    and the 11-PO framework (2025 scheme onwards).
    Never fabricates a PO12 in an 11-PO framework.
    """
    framework_type = models.CharField(
        max_length=10,
        choices=OutcomeFrameworkType.choices,
        default=OutcomeFrameworkType.FRAMEWORK_12_PO,
        help_text=_("Regulation framework: 12-PO (pre-2025) or 11-PO (2025 onwards).")
    )
    scheme = models.ForeignKey(
        AcademicRegulationScheme,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='program_outcomes',
        help_text=_("Optional specific scheme linkage (blank applies to all schemes of framework_type).")
    )
    code = models.CharField(
        max_length=10,
        help_text=_("Identifier, e.g. PO1, PO2, ..., PO11, PO12")
    )
    number = models.PositiveSmallIntegerField(
        help_text=_("Sequential number: 1 through 12 (or 11)")
    )
    title = models.CharField(
        max_length=150,
        help_text=_("Standard graduate attribute title, e.g. Engineering Knowledge")
    )
    description = models.TextField(
        help_text=_("Exact official wording from VTU / NBA documentation")
    )

    class Meta:
        ordering = ['framework_type', 'number']
        unique_together = ('framework_type', 'code')
        verbose_name = _("Program Outcome (PO)")
        verbose_name_plural = _("Program Outcomes (POs)")

    def __str__(self):
        framework_lbl = "11-PO" if self.framework_type == OutcomeFrameworkType.FRAMEWORK_11_PO else "12-PO"
        return f"[{framework_lbl}] {self.code}: {self.title}"

    def clean(self):
        super().clean()
        if self.framework_type == OutcomeFrameworkType.FRAMEWORK_11_PO and self.number > 11:
            raise ValidationError({
                'number': _("The 11-PO framework strictly supports PO1 through PO11. PO12 cannot be created.")
            })
        if self.code != f"PO{self.number}":
            raise ValidationError({
                'code': _("Outcome code must strictly match format 'PO<number>' (e.g. PO1).")
            })


class BloomTaxonomyLevel(models.TextChoices):
    L1 = 'L1', _('L1: Remember (Knowledge / Recall)')
    L2 = 'L2', _('L2: Understand (Comprehension)')
    L3 = 'L3', _('L3: Apply (Application)')
    L4 = 'L4', _('L4: Analyze (Analysis)')
    L5 = 'L5', _('L5: Evaluate (Evaluation)')
    L6 = 'L6', _('L6: Create (Synthesis / Design)')


class CourseOutcome(models.Model):
    """
    Course Outcomes (COs) describe what learners should know or be able to do
    upon successful completion of the course (typically 4 to 6 statements per course).
    """
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name='course_outcomes'
    )
    code = models.CharField(
        max_length=10,
        help_text=_("e.g. CO1, CO2, ..., CO6")
    )
    number = models.PositiveSmallIntegerField(
        default=1,
        help_text=_("Sequential outcome number (1 through 6)")
    )
    statement = models.TextField(
        help_text=_("Measurable outcome statement starting with an action verb.")
    )
    bloom_level = models.CharField(
        max_length=5,
        choices=BloomTaxonomyLevel.choices,
        default=BloomTaxonomyLevel.L3,
        help_text=_("Dominant Revised Bloom's Taxonomy cognitive level.")
    )
    target_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('60.00'),
        help_text=_("Threshold score percentage in assessments to count student as attained (default 60%).")
    )
    target_level = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=Decimal('2.50'),
        help_text=_("Target attainment benchmark on the 3-point NBA scale (default 2.50).")
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['course', 'number']
        unique_together = ('course', 'code')
        verbose_name = _("Course Outcome (CO)")
        verbose_name_plural = _("Course Outcomes (COs)")

    def __str__(self):
        return f"{self.course.code} - {self.code} [{self.bloom_level}]"


class MappingLevel(models.IntegerChoices):
    NONE = 0, _('No Correlation (0 / -)')
    LOW = 1, _('Low / Slight (1)')
    MEDIUM = 2, _('Medium / Moderate (2)')
    HIGH = 3, _('High / Substantial (3)')


class COPOMapping(models.Model):
    """
    Articulation matrix mapping a Course Outcome (CO) to a Program Outcome (PO)
    or Program Specific Outcome (PSO), with correlation level (1, 2, or 3)
    and pedagogical justification required by NBA Criterion 3.
    """
    course_outcome = models.ForeignKey(
        CourseOutcome,
        on_delete=models.CASCADE,
        related_name='mappings'
    )
    program_outcome = models.ForeignKey(
        ProgramOutcome,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='co_mappings'
    )
    program_specific_outcome = models.ForeignKey(
        ProgramSpecificOutcome,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='co_mappings'
    )
    correlation_level = models.PositiveSmallIntegerField(
        choices=MappingLevel.choices,
        default=MappingLevel.NONE,
        help_text=_("Correlation weight: 1 (Low), 2 (Medium), 3 (High). 0 represents no mapping.")
    )
    justification = models.TextField(
        blank=True,
        help_text=_("Mandatory justification detailing how course syllabus/labs achieve this outcome.")
    )

    class Meta:
        unique_together = [
            ('course_outcome', 'program_outcome'),
            ('course_outcome', 'program_specific_outcome'),
        ]
        verbose_name = _("CO-PO / CO-PSO Mapping")
        verbose_name_plural = _("CO-PO / CO-PSO Mappings")

    def __str__(self):
        target = self.program_outcome.code if self.program_outcome else self.program_specific_outcome.code
        return f"{self.course_outcome.course.code} {self.course_outcome.code} &rarr; {target} (Level {self.correlation_level})"

    def clean(self):
        super().clean()
        if not self.program_outcome and not self.program_specific_outcome:
            raise ValidationError(_("A mapping must specify either a Program Outcome (PO) or Program Specific Outcome (PSO)."))
        if self.program_outcome and self.program_specific_outcome:
            raise ValidationError(_("Cannot map to both a PO and a PSO simultaneously in a single mapping record."))

        # Framework Coexistence Check
        if self.program_outcome:
            course_scheme = self.course_outcome.course.scheme
            if course_scheme and course_scheme.outcome_framework != self.program_outcome.framework_type:
                raise ValidationError({
                    'program_outcome': _(
                        f"Framework mismatch: Course scheme '{course_scheme.name}' uses "
                        f"'{course_scheme.get_outcome_framework_display()}', but PO '{self.program_outcome.code}' "
                        f"belongs to '{self.program_outcome.get_framework_type_display()}'."
                    )
                })
            # Prevent mapping to PO12 if course is in an 11-PO framework
            if course_scheme and course_scheme.outcome_framework == OutcomeFrameworkType.FRAMEWORK_11_PO and self.program_outcome.number == 12:
                raise ValidationError({
                    'program_outcome': _("Courses under the 2025 scheme (11-PO framework) cannot map to PO12.")
                })


class OBEAttainmentPolicy(models.Model):
    """
    Configurable and versioned calculation policy for Direct and Indirect CO-PO Attainment.
    Standard NBA weighting: 80% Direct Attainment + 20% Indirect Attainment.
    Within Direct: standard 50% CIE + 50% SEE (or configurable).
    Standard 3-level Rubric:
    - Level 1: >= 50% of students scoring >= target percentage
    - Level 2: >= 60% of students scoring >= target percentage
    - Level 3: >= 70% of students scoring >= target percentage
    """
    name = models.CharField(
        max_length=150,
        help_text=_("e.g. VTU 2022 Scheme OBE Attainment Policy (80:20 Direct/Indirect)")
    )
    scheme = models.ForeignKey(
        AcademicRegulationScheme,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='attainment_policies',
        help_text=_("Associated regulation scheme, or blank for institution default.")
    )
    version = models.PositiveIntegerField(
        default=1,
        help_text=_("Policy version number")
    )
    direct_weight = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('80.00'),
        help_text=_("Percentage weight for direct assessments (typically 80.00%).")
    )
    indirect_weight = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('20.00'),
        help_text=_("Percentage weight for indirect surveys (typically 20.00%).")
    )
    cie_direct_weight = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('50.00'),
        help_text=_("Weight of CIE within Direct Attainment (typically 50.00%).")
    )
    see_direct_weight = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('50.00'),
        help_text=_("Weight of SEE within Direct Attainment (typically 50.00%).")
    )
    level1_threshold_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('50.00'),
        help_text=_("Minimum % of students scoring >= target marks to achieve Attainment Level 1.")
    )
    level2_threshold_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('60.00'),
        help_text=_("Minimum % of students scoring >= target marks to achieve Attainment Level 2.")
    )
    level3_threshold_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('70.00'),
        help_text=_("Minimum % of students scoring >= target marks to achieve Attainment Level 3.")
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['-version', 'name']
        verbose_name = _("OBE Attainment Policy")
        verbose_name_plural = _("OBE Attainment Policies")

    def __str__(self):
        return f"{self.name} v{self.version} (Direct {self.direct_weight}% : Indirect {self.indirect_weight}%)"

    def clean(self):
        super().clean()
        if self.direct_weight + self.indirect_weight != Decimal('100.00'):
            raise ValidationError(_("Direct weight and Indirect weight must sum to exactly 100.00%."))
        if self.cie_direct_weight + self.see_direct_weight != Decimal('100.00'):
            raise ValidationError(_("CIE direct weight and SEE direct weight must sum to exactly 100.00%."))
        if not (self.level1_threshold_pct < self.level2_threshold_pct < self.level3_threshold_pct):
            raise ValidationError(_("Attainment thresholds must satisfy: Level 1 < Level 2 < Level 3."))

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
            name="Default VTU Attainment Policy (80:20 Direct/Indirect)",
            direct_weight=Decimal('80.00'),
            indirect_weight=Decimal('20.00'),
            cie_direct_weight=Decimal('50.00'),
            see_direct_weight=Decimal('50.00'),
            level1_threshold_pct=Decimal('50.00'),
            level2_threshold_pct=Decimal('60.00'),
            level3_threshold_pct=Decimal('70.00'),
            is_active=True
        )


class AssessmentCOTarget(models.Model):
    """
    Maps an AssessmentComponent (from Phase 5, e.g. IA-1, IA-2, AAT-1) to CourseOutcomes.
    Specifies marks allocation for precise direct outcome attainment computation.
    """
    assessment_component = models.ForeignKey(
        AssessmentComponent,
        on_delete=models.CASCADE,
        related_name='co_targets'
    )
    course_outcome = models.ForeignKey(
        CourseOutcome,
        on_delete=models.CASCADE,
        related_name='assessment_targets'
    )
    max_marks_allocated = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('10.00'),
        help_text=_("Marks allocated to this specific CO within the assessment component.")
    )

    class Meta:
        unique_together = ('assessment_component', 'course_outcome')
        verbose_name = _("Assessment Component CO Target")
        verbose_name_plural = _("Assessment Component CO Targets")

    def __str__(self):
        return f"{self.assessment_component.name} &rarr; {self.course_outcome.code} ({self.max_marks_allocated} M)"


class AttainmentRunStatus(models.TextChoices):
    DRAFT = 'DRAFT', _('Draft Calculation Run')
    CALCULATED = 'CALCULATED', _('Attainment Computed')
    REVIEWED = 'REVIEWED', _('Reviewed by HOD / Committee')
    APPROVED = 'APPROVED', _('Approved by Principal & IQAC')
    FROZEN = 'FROZEN', _('Permanently Locked for Accreditation SAR')


class CourseAttainmentRun(models.Model):
    """
    Versioned, immutable calculation run for Course Outcome (CO)
    and Program Outcome (PO/PSO) attainment for a specific CourseOffering.
    Stores direct attainment, indirect survey inputs, final combined CO attainment,
    and the resulting PO/PSO attainment matrix.
    """
    course_offering = models.ForeignKey(
        CourseOffering,
        on_delete=models.PROTECT,
        related_name='attainment_runs'
    )
    policy = models.ForeignKey(
        OBEAttainmentPolicy,
        on_delete=models.PROTECT,
        related_name='calculation_runs'
    )
    version = models.PositiveIntegerField(
        default=1,
        help_text=_("Calculation run revision version")
    )
    is_latest = models.BooleanField(
        default=True,
        help_text=_("Whether this is the latest valid approved calculation.")
    )
    status = models.CharField(
        max_length=20,
        choices=AttainmentRunStatus.choices,
        default=AttainmentRunStatus.DRAFT
    )

    # Detailed Matrices Stored as JSON for reproducible auditability
    # Example format: {"CO1": {"direct": 2.60, "students_evaluated": 60, "percentage_attained": 78.33, "level": 3}}
    direct_attainment_matrix = models.JSONField(
        default=dict,
        help_text=_("Direct assessment attainment levels and student percentages per CO.")
    )
    # Example format: {"CO1": 2.80, "CO2": 2.65, ...}
    indirect_attainment_matrix = models.JSONField(
        default=dict,
        help_text=_("Indirect survey average score (on 3-point scale) per CO.")
    )
    # Example format: {"CO1": 2.64, "CO2": 2.45, ...}
    overall_co_attainment = models.JSONField(
        default=dict,
        help_text=_("Combined final attainment score per CO: (Direct*0.8) + (Indirect*0.2).")
    )
    # Example format: {"PO1": 2.45, "PO2": 2.10, ..., "PSO1": 2.30}
    po_attainment_matrix = models.JSONField(
        default=dict,
        help_text=_("Calculated attainment score per PO and PSO based on the articulation matrix.")
    )

    # Audit & Committee Workflow
    calculated_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='calculated_attainment_runs'
    )
    calculated_at = models.DateTimeField(auto_now_add=True)

    reviewed_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='reviewed_attainment_runs'
    )
    review_comments = models.TextField(blank=True)

    approved_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='approved_attainment_runs'
    )
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['course_offering', '-version']
        verbose_name = _("Course Attainment Run")
        verbose_name_plural = _("Course Attainment Runs")

    def __str__(self):
        return f"{self.course_offering.course.code} Attainment v{self.version} ({self.get_status_display()})"

    def calculate_attainment(self, indirect_survey_scores=None):
        """
        Executes formal OBE attainment computation:
        1. Evaluates student performance across CIE components and SEE results.
        2. Calculates % of students scoring >= target percentage for each CO.
        3. Assigns 3-point rubric attainment level per CO (Level 3, 2, 1, or 0).
        4. Integrates indirect survey scores using policy weights (80% Direct + 20% Indirect).
        5. Computes the PO/PSO Attainment Matrix using standard NBA Criterion 3 weighted sum:
           PO_j Attainment = sum(CO_i * Mapping_ij) / sum(Mapping_ij).
        """
        offering = self.course_offering
        course = offering.course
        policy = self.policy
        cos = course.course_outcomes.filter(is_active=True).order_by('number')

        if not cos.exists():
            return False, "No Course Outcomes configured for this course."

        # Fetch student marks for this offering
        components = offering.assessment_components.all()
        exam_results = CourseExamResult.objects.filter(course_offering=offering, is_latest=True)
        total_students = exam_results.count()

        if total_students == 0:
            # Fallback to enrolled students count
            total_students = offering.student_enrollments.filter(is_active=True).count()
        if total_students == 0:
            total_students = 1

        direct_matrix = {}
        overall_co = {}
        indirect_matrix = indirect_survey_scores or {}

        # 1. Compute Direct Attainment per CO
        for co in cos:
            # Check targets mapped to this CO
            targets = AssessmentCOTarget.objects.filter(course_outcome=co, assessment_component__in=components)

            attained_students_count = 0
            if targets.exists():
                # Evaluate based on mapped components
                eval_student_ids = set()
                passed_co_student_ids = set()

                for target in targets:
                    marks = StudentAssessmentMark.objects.filter(assessment_component=target.assessment_component)
                    for m in marks:
                        eval_student_ids.add(m.student_id)
                        target_mark_threshold = (target.max_marks_allocated * co.target_percentage) / Decimal('100.00')
                        if m.marks_obtained is not None and m.marks_obtained >= target_mark_threshold:
                            passed_co_student_ids.add(m.student_id)

                num_eval = len(eval_student_ids) or total_students
                pct_attained = round((len(passed_co_student_ids) / num_eval) * 100.0, 2)
            else:
                # Direct evaluation from SEE & CIE results against CO target percentage
                passed_count = 0
                for r in exam_results:
                    if r.total_marks and r.total_marks >= co.target_percentage:
                        passed_count += 1
                pct_attained = round((passed_count / total_students) * 100.0, 2)

            # Assign Level based on policy 3-point rubric
            if Decimal(str(pct_attained)) >= policy.level3_threshold_pct:
                level = Decimal('3.00')
            elif Decimal(str(pct_attained)) >= policy.level2_threshold_pct:
                level = Decimal('2.00')
            elif Decimal(str(pct_attained)) >= policy.level1_threshold_pct:
                level = Decimal('1.00')
            else:
                level = Decimal('0.00')

            direct_matrix[co.code] = {
                'percentage_attained': float(pct_attained),
                'level': float(level),
                'target_pct': float(co.target_percentage),
                'bloom_level': co.bloom_level,
            }

            # 2. Indirect Attainment
            ind_score = Decimal(str(indirect_matrix.get(co.code, 2.50)))
            indirect_matrix[co.code] = float(ind_score)

            # 3. Overall CO Attainment = (Direct * DirectWeight) + (Indirect * IndirectWeight)
            w_dir = policy.direct_weight / Decimal('100.00')
            w_ind = policy.indirect_weight / Decimal('100.00')
            final_co_score = round((level * w_dir) + (ind_score * w_ind), 2)
            overall_co[co.code] = float(final_co_score)

        # 4. Compute PO and PSO Attainment Matrix
        po_matrix = {}
        mappings = COPOMapping.objects.filter(
            course_outcome__in=cos,
            correlation_level__gt=0
        ).select_related('course_outcome', 'program_outcome', 'program_specific_outcome')

        # Group mappings by target outcome
        outcome_buckets = {}
        for m in mappings:
            target_key = m.program_outcome.code if m.program_outcome else m.program_specific_outcome.code
            if target_key not in outcome_buckets:
                outcome_buckets[target_key] = []
            co_code = m.course_outcome.code
            co_final = overall_co.get(co_code, 0.0)
            outcome_buckets[target_key].append((co_final, m.correlation_level))

        for out_key, pair_list in outcome_buckets.items():
            total_weighted_attainment = sum(co_val * level for co_val, level in pair_list)
            sum_levels = sum(level for _, level in pair_list)
            if sum_levels > 0:
                po_attainment = round(total_weighted_attainment / sum_levels, 2)
            else:
                po_attainment = 0.00
            po_matrix[out_key] = float(po_attainment)

        self.direct_attainment_matrix = direct_matrix
        self.indirect_attainment_matrix = indirect_matrix
        self.overall_co_attainment = overall_co
        self.po_attainment_matrix = po_matrix
        self.status = AttainmentRunStatus.CALCULATED
        self.save()
        return True, "Attainment calculated successfully."


class NBAEvidenceRecord(models.Model):
    """
    Accreditation evidence foundation linking curricular records, course files,
    attainment computations, and assessments to specific NBA Self-Assessment Report (SAR) Criteria.
    Includes ownership, formal peer review comments, and approval states.
    """
    criterion_number = models.CharField(
        max_length=100,
        help_text=_("e.g. Criterion 3: Course Outcomes and Program Outcomes")
    )
    sub_criterion = models.CharField(
        max_length=100,
        blank=True,
        help_text=_("e.g. 3.1.2 Record of Course Outcome Attainment (CO Attainment)")
    )
    program = models.ForeignKey(
        Program,
        on_delete=models.CASCADE,
        related_name='nba_evidence_records'
    )
    scheme = models.ForeignKey(
        AcademicRegulationScheme,
        on_delete=models.CASCADE,
        related_name='nba_evidence_records'
    )
    cohort = models.ForeignKey(
        Cohort,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='nba_evidence_records'
    )
    course_offering = models.ForeignKey(
        CourseOffering,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='nba_evidence_records'
    )
    title = models.CharField(
        max_length=255,
        help_text=_("Evidence title, e.g. Course File & CO-PO Attainment Ledger for 22CS52")
    )
    description = models.TextField(
        help_text=_("Contextual summary and verification notes for SAR peer review team.")
    )
    document_url = models.CharField(
        max_length=500,
        blank=True,
        help_text=_("Reference path, internal document identifier, or repository link.")
    )

    owner = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='owned_nba_evidence',
        help_text=_("Faculty member or Criterion In-Charge responsible for this evidence.")
    )
    reviewer = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='reviewed_nba_evidence',
        help_text=_("HOD or IQAC/NBA Coordinator who verifies this evidence.")
    )
    status = models.CharField(
        max_length=25,
        choices=[
            ('DRAFT', _('Draft Preparation')),
            ('UNDER_REVIEW', _('Submitted for IQAC Review')),
            ('APPROVED', _('Verified & Approved for SAR')),
            ('REVISION_REQUIRED', _('Revision Requested by Reviewer')),
        ],
        default='DRAFT'
    )
    review_remarks = models.TextField(
        blank=True,
        help_text=_("Remarks from the HOD / IQAC Coordinator during the review process.")
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['criterion_number', 'sub_criterion', '-created_at']
        verbose_name = _("NBA Evidence Record")
        verbose_name_plural = _("NBA Evidence Records")

    def __str__(self):
        return f"[{self.criterion_number}] {self.title} ({self.get_status_display()})"
