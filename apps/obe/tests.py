from datetime import date
from decimal import Decimal
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError

from apps.accounts.models import Role, UserProfile
from apps.institution.models import (
    Institution, Department, Program, AcademicYear, AcademicRegulationScheme,
    OutcomeFrameworkType, Cohort, Semester, Section
)
from apps.academics.models import Course, CourseOffering
from apps.faculty.models import FacultyProfile, FacultyCourseAssignment
from apps.students.models import StudentProfile, StudentCourseEnrollment
from apps.assessment.models import (
    AssessmentSchemePolicy, AssessmentComponent, StudentAssessmentMark,
    CourseCIEConsolidation, ComponentType, CIEStatus, TestAggregationRule
)
from apps.examinations.models import (
    ExaminationSession, GradingPolicy, CourseExamResult,
    ResultPublicationState, ResultStatus, ExamType
)
from apps.obe.models import (
    ProgramEducationalObjective, ProgramSpecificOutcome, ProgramOutcome,
    CourseOutcome, COPOMapping, OBEAttainmentPolicy, AssessmentCOTarget,
    CourseAttainmentRun, NBAEvidenceRecord, BloomTaxonomyLevel, MappingLevel, AttainmentRunStatus
)
from apps.obe.forms import OBEAttainmentPolicyForm


class POFrameworkCoexistenceUnitTests(TestCase):
    def setUp(self):
        self.scheme_2022 = AcademicRegulationScheme.objects.create(
            name="VTU 2022 Scheme",
            scheme_year=2022,
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_12_PO,
            issuing_authority="VTU Belagavi",
            source_document_title="VTU 2022 Regulations",
            verification_status="VERIFIED"
        )
        self.scheme_2025 = AcademicRegulationScheme.objects.create(
            name="VTU 2025 Scheme",
            scheme_year=2025,
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_11_PO,
            issuing_authority="VTU Belagavi",
            source_document_title="VTU 2025 Regulations",
            verification_status="VERIFIED"
        )

    def test_12_po_framework_allows_po12(self):
        # 12-PO framework supports PO1 through PO12
        po12 = ProgramOutcome(
            framework_type=OutcomeFrameworkType.FRAMEWORK_12_PO,
            scheme=self.scheme_2022,
            code="PO12",
            number=12,
            title="Life-long Learning",
            description="Recognize the need for, and have the preparation and ability to engage in independent and life-long learning."
        )
        po12.full_clean()
        po12.save()
        self.assertEqual(po12.number, 12)
        self.assertEqual(po12.code, "PO12")

    def test_11_po_framework_strictly_forbids_po12(self):
        # 11-PO framework must strictly prevent creating PO12
        po12_invalid = ProgramOutcome(
            framework_type=OutcomeFrameworkType.FRAMEWORK_11_PO,
            scheme=self.scheme_2025,
            code="PO12",
            number=12,
            title="Fake PO12",
            description="Attempting to fabricate a 12th PO in an 11-PO framework."
        )
        with self.assertRaises(ValidationError) as ctx:
            po12_invalid.full_clean()
        self.assertIn('number', ctx.exception.message_dict)

    def test_coexistence_both_frameworks_simultaneously(self):
        # Both PO1 for 12-PO and PO1 for 11-PO can coexist cleanly
        po1_12 = ProgramOutcome.objects.create(
            framework_type=OutcomeFrameworkType.FRAMEWORK_12_PO,
            code="PO1",
            number=1,
            title="Engineering Knowledge (12-PO)",
            description="Description 12-PO"
        )
        po1_11 = ProgramOutcome.objects.create(
            framework_type=OutcomeFrameworkType.FRAMEWORK_11_PO,
            code="PO1",
            number=1,
            title="Engineering Knowledge (11-PO)",
            description="Description 11-PO"
        )
        self.assertEqual(ProgramOutcome.objects.filter(code="PO1").count(), 2)
        self.assertNotEqual(po1_12.pk, po1_11.pk)


class OBEAttainmentPolicyValidationUnitTests(TestCase):
    def test_attainment_policy_validation_success(self):
        form = OBEAttainmentPolicyForm(data={
            'name': 'Valid Policy',
            'version': 1,
            'direct_weight': '80.00',
            'indirect_weight': '20.00',
            'cie_direct_weight': '50.00',
            'see_direct_weight': '50.00',
            'level1_threshold_pct': '50.00',
            'level2_threshold_pct': '60.00',
            'level3_threshold_pct': '70.00',
            'is_active': True,
        })
        self.assertTrue(form.is_valid())

    def test_attainment_policy_invalid_weights(self):
        # Direct + Indirect != 100%
        pol = OBEAttainmentPolicy(
            name='Invalid Weights',
            direct_weight=Decimal('70.00'),
            indirect_weight=Decimal('20.00'), # sum 90%
            cie_direct_weight=Decimal('50.00'),
            see_direct_weight=Decimal('50.00'),
            level1_threshold_pct=Decimal('50.00'),
            level2_threshold_pct=Decimal('60.00'),
            level3_threshold_pct=Decimal('70.00'),
        )
        with self.assertRaises(ValidationError):
            pol.full_clean()


class OBEWorkflowIntegrationTests(TestCase):
    def setUp(self):
        self.client = Client()

        # Users
        self.admin = User.objects.create_user(username='obe_admin', password='password123')
        self.admin.profile.role = Role.SUPER_ADMIN
        self.admin.profile.save()

        self.hod = User.objects.create_user(username='obe_hod', password='password123')
        self.hod.profile.role = Role.HOD
        self.hod.profile.save()

        self.faculty_user = User.objects.create_user(username='obe_faculty', password='password123')
        self.faculty_user.profile.role = Role.FACULTY
        self.faculty_user.profile.save()

        self.student_user = User.objects.create_user(username='obe_student', password='password123')
        self.student_user.profile.role = Role.STUDENT
        self.student_user.profile.save()

        # Institution Structure
        self.inst = Institution.objects.create(name="Apex College of Engineering", code="1VA")
        self.dept = Department.objects.create(institution=self.inst, name="Computer Science & Engineering", code="CSE")
        self.prog = Program.objects.create(name="B.E. Computer Science", code="CS", department=self.dept)
        self.ay = AcademicYear.objects.create(name="2024-2025", start_date=date(2024, 8, 1), end_date=date(2025, 7, 31), is_current=True)
        self.ay_2025 = AcademicYear.objects.create(name="2025-2026", start_date=date(2025, 8, 1), end_date=date(2026, 7, 31), is_current=False)

        self.scheme_2022 = AcademicRegulationScheme.objects.create(
            name="VTU 2022 Scheme",
            scheme_year=2022,
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_12_PO,
            issuing_authority="VTU Belagavi",
            source_document_title="VTU 2022 Regulations",
            verification_status="VERIFIED"
        )
        self.scheme_2025 = AcademicRegulationScheme.objects.create(
            name="VTU 2025 Scheme",
            scheme_year=2025,
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_11_PO,
            issuing_authority="VTU Belagavi",
            source_document_title="VTU 2025 Regulations",
            verification_status="VERIFIED"
        )

        self.cohort_2022 = Cohort.objects.create(
            name="CSE 2022-2026",
            admission_academic_year=self.ay,
            program=self.prog,
            regulation_scheme=self.scheme_2022,
            expected_graduation_year=2026
        )
        self.cohort_2025 = Cohort.objects.create(
            name="CSE 2025-2029",
            admission_academic_year=self.ay_2025,
            program=self.prog,
            regulation_scheme=self.scheme_2025,
            expected_graduation_year=2029
        )

        self.sem5 = Semester.objects.create(program=self.prog, number=5, name="5th Semester")
        self.sec = Section.objects.create(name="A", cohort=self.cohort_2022, semester=self.sem5, academic_year=self.ay)

        self.faculty = FacultyProfile.objects.create(
            user=self.faculty_user,
            employee_id="EMP-OBE-01",
            department=self.dept,
            date_of_joining=date(2020, 1, 1),
            qualification="Ph.D."
        )
        self.student = StudentProfile.objects.create(
            user=self.student_user,
            usn="1VA22CS001",
            program=self.prog,
            cohort=self.cohort_2022,
            current_section=self.sec,
            admission_date=date(2022, 9, 1)
        )

        # Courses
        self.course_12po = Course.objects.create(
            department=self.dept,
            scheme=self.scheme_2022,
            code="22CS52",
            title="Computer Networks",
            credits=4,
            total_cie_marks=50,
            total_see_marks=50
        )
        self.course_11po = Course.objects.create(
            department=self.dept,
            scheme=self.scheme_2025,
            code="25CS101",
            title="Python Programming",
            credits=4,
            total_cie_marks=50,
            total_see_marks=50
        )

        self.offering = CourseOffering.objects.create(
            course=self.course_12po,
            academic_year=self.ay,
            semester=self.sem5,
            section=self.sec,
            is_active=True
        )
        StudentCourseEnrollment.objects.create(
            course_offering=self.offering,
            student=self.student,
            is_active=True
        )

        # POs and PSOs
        self.po1_12 = ProgramOutcome.objects.create(
            framework_type=OutcomeFrameworkType.FRAMEWORK_12_PO,
            code="PO1", number=1, title="Engineering Knowledge", description="PO1 Desc"
        )
        self.po2_12 = ProgramOutcome.objects.create(
            framework_type=OutcomeFrameworkType.FRAMEWORK_12_PO,
            code="PO2", number=2, title="Problem Analysis", description="PO2 Desc"
        )
        self.po12_12 = ProgramOutcome.objects.create(
            framework_type=OutcomeFrameworkType.FRAMEWORK_12_PO,
            code="PO12", number=12, title="Life-long Learning", description="PO12 Desc"
        )

        self.po1_11 = ProgramOutcome.objects.create(
            framework_type=OutcomeFrameworkType.FRAMEWORK_11_PO,
            code="PO1", number=1, title="Engineering Knowledge 11", description="PO1 11-PO Desc"
        )

        self.pso1 = ProgramSpecificOutcome.objects.create(
            program=self.prog, code="PSO1", title="Software Engineering", description="PSO1 Desc", order=1
        )

        # Course Outcomes for 22CS52
        self.co1 = CourseOutcome.objects.create(
            course=self.course_12po, code="CO1", number=1,
            statement="Understand protocol architectures", bloom_level=BloomTaxonomyLevel.L2,
            target_percentage=Decimal('60.00'), target_level=Decimal('2.50')
        )
        self.co2 = CourseOutcome.objects.create(
            course=self.course_12po, code="CO2", number=2,
            statement="Apply routing algorithms", bloom_level=BloomTaxonomyLevel.L3,
            target_percentage=Decimal('60.00'), target_level=Decimal('2.50')
        )

        # Course Outcomes for 25CS101 (11-PO scheme)
        self.co1_11 = CourseOutcome.objects.create(
            course=self.course_11po, code="CO1", number=1,
            statement="Understand Python basics", bloom_level=BloomTaxonomyLevel.L2,
            target_percentage=Decimal('60.00'), target_level=Decimal('2.50')
        )

        # Attainment Policy
        self.policy = OBEAttainmentPolicy.objects.create(
            name="VTU 2022 Scheme OBE Policy",
            scheme=self.scheme_2022,
            direct_weight=Decimal('80.00'),
            indirect_weight=Decimal('20.00'),
            cie_direct_weight=Decimal('50.00'),
            see_direct_weight=Decimal('50.00'),
            level1_threshold_pct=Decimal('50.00'),
            level2_threshold_pct=Decimal('60.00'),
            level3_threshold_pct=Decimal('70.00'),
            is_active=True
        )

    def test_copo_mapping_framework_compatibility(self):
        # 1. Valid: 12-PO course maps to PO12
        mapping_valid = COPOMapping(
            course_outcome=self.co1,
            program_outcome=self.po12_12,
            correlation_level=MappingLevel.MEDIUM,
            justification="Lifelong network skills"
        )
        mapping_valid.full_clean()
        mapping_valid.save()
        self.assertEqual(mapping_valid.correlation_level, 2)

        # 2. Invalid: 11-PO course cannot map to 12-PO outcome!
        mapping_mismatch = COPOMapping(
            course_outcome=self.co1_11,
            program_outcome=self.po12_12,
            correlation_level=MappingLevel.MEDIUM,
            justification="Invalid cross-framework mapping"
        )
        with self.assertRaises(ValidationError) as ctx:
            mapping_mismatch.full_clean()
        self.assertIn('program_outcome', ctx.exception.message_dict)

    def test_copo_matrix_view_and_inline_update(self):
        self.client.login(username='obe_faculty', password='password123')
        matrix_url = reverse('obe:copo_matrix', kwargs={'course_id': self.course_12po.pk})
        response = self.client.get(matrix_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'CO1')
        self.assertContains(response, 'PO12')

        # Update a mapping cell
        update_url = reverse('obe:mapping_update')
        post_res = self.client.post(update_url, {
            'co_id': self.co1.pk,
            'target_type': 'PO',
            'target_id': self.po1_12.pk,
            'correlation_level': '3',
            'justification': 'Direct fundamental principles'
        })
        self.assertEqual(post_res.status_code, 302)

        mapping = COPOMapping.objects.get(course_outcome=self.co1, program_outcome=self.po1_12)
        self.assertEqual(mapping.correlation_level, 3)

    def test_attainment_calculation_engine_and_matrix_computation(self):
        # Setup assessment marks & exam result
        comp = AssessmentComponent.objects.create(
            course_offering=self.offering,
            name="IA-1",
            component_type=ComponentType.INTERNAL_TEST,
            max_marks=Decimal('50.00'),
            weightage=Decimal('30.00'),
            conducted_date=date(2024, 10, 15)
        )
        StudentAssessmentMark.objects.create(
            assessment_component=comp,
            student=self.student,
            marks_obtained=Decimal('45.00'), # 90% > 60% target
            entered_by=self.faculty_user
        )
        AssessmentCOTarget.objects.create(
            assessment_component=comp,
            course_outcome=self.co1,
            max_marks_allocated=Decimal('25.00')
        )
        AssessmentCOTarget.objects.create(
            assessment_component=comp,
            course_outcome=self.co2,
            max_marks_allocated=Decimal('25.00')
        )

        # Setup Mappings
        COPOMapping.objects.create(course_outcome=self.co1, program_outcome=self.po1_12, correlation_level=3)
        COPOMapping.objects.create(course_outcome=self.co2, program_outcome=self.po1_12, correlation_level=3)
        COPOMapping.objects.create(course_outcome=self.co2, program_outcome=self.po2_12, correlation_level=2)

        # Trigger Calculation Run
        run = CourseAttainmentRun.objects.create(
            course_offering=self.offering,
            policy=self.policy,
            version=1,
            calculated_by=self.faculty_user
        )
        success, msg = run.calculate_attainment(indirect_survey_scores={'CO1': 2.50, 'CO2': 2.50})
        self.assertTrue(success)

        # Verify Direct Attainment: 100% attained -> Level 3 (>= 70%)
        # Final CO Attainment = (3.0 * 0.8) + (2.5 * 0.2) = 2.4 + 0.5 = 2.90
        self.assertEqual(run.overall_co_attainment.get('CO1'), 2.90)
        self.assertEqual(run.overall_co_attainment.get('CO2'), 2.90)

        # Verify PO Attainment Matrix:
        # PO1: (2.90 * 3 + 2.90 * 3) / (3 + 3) = 2.90
        # PO2: (2.90 * 2) / 2 = 2.90
        self.assertEqual(run.po_attainment_matrix.get('PO1'), 2.90)
        self.assertEqual(run.po_attainment_matrix.get('PO2'), 2.90)

    def test_attainment_run_versioning_preserves_history(self):
        self.client.login(username='obe_hod', password='password123')

        # Create approved version 1
        run1 = CourseAttainmentRun.objects.create(
            course_offering=self.offering,
            policy=self.policy,
            version=1,
            is_latest=True,
            status=AttainmentRunStatus.APPROVED,
            calculated_by=self.faculty_user,
            overall_co_attainment={'CO1': 2.80},
            po_attainment_matrix={'PO1': 2.80}
        )

        # Trigger recalculation via POST
        calc_url = reverse('obe:calculate_attainment', kwargs={'offering_id': self.offering.pk})
        response = self.client.post(calc_url)
        self.assertEqual(response.status_code, 302)

        # Verify run1 was archived and not deleted or overwritten!
        run1.refresh_from_db()
        self.assertFalse(run1.is_latest)
        self.assertEqual(run1.version, 1)

        # Verify run2 is version 2 and is_latest=True
        run2 = CourseAttainmentRun.objects.get(course_offering=self.offering, is_latest=True)
        self.assertEqual(run2.version, 2)
        self.assertTrue(run2.is_latest)

    def test_nba_evidence_creation_and_review(self):
        # 1. Faculty logs evidence
        self.client.login(username='obe_faculty', password='password123')
        add_url = reverse('obe:evidence_add')
        post_res = self.client.post(add_url, {
            'criterion_number': 'Criterion 3: Course Outcomes',
            'sub_criterion': '3.1.2 Record of CO Attainment',
            'program': self.prog.pk,
            'scheme': self.scheme_2022.pk,
            'title': 'Course File 22CS52',
            'description': 'Audited syllabus and exam scripts',
        })
        self.assertEqual(post_res.status_code, 302)
        evidence = NBAEvidenceRecord.objects.get(title='Course File 22CS52')
        self.assertEqual(evidence.status, 'DRAFT')

        # 2. HOD reviews and approves evidence
        self.client.login(username='obe_hod', password='password123')
        rev_url = reverse('obe:evidence_review', kwargs={'pk': evidence.pk})
        rev_res = self.client.post(rev_url, {
            'status': 'APPROVED',
            'review_remarks': 'Verified against SAR Criterion 3 requirements. Approved.'
        })
        self.assertEqual(rev_res.status_code, 302)
        evidence.refresh_from_db()
        self.assertEqual(evidence.status, 'APPROVED')
        self.assertEqual(evidence.reviewer, self.hod)

    def test_role_security_restrictions(self):
        # Student cannot access PEO creation or attainment calculation
        self.client.login(username='obe_student', password='password123')
        peo_add_url = reverse('obe:peo_add')
        res = self.client.get(peo_add_url)
        self.assertEqual(res.status_code, 403)

        calc_url = reverse('obe:calculate_attainment', kwargs={'offering_id': self.offering.pk})
        res_calc = self.client.post(calc_url)
        self.assertEqual(res_calc.status_code, 403)
