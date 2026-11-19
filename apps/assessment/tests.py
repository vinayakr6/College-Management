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
from apps.attendance.models import AttendancePolicy, ClassSession, AttendanceRecord, AttendanceStatus, SessionStatus
from apps.assessment.models import (
    AssessmentSchemePolicy, AssessmentComponent, StudentAssessmentMark,
    CourseCIEConsolidation, ComponentType, CIEStatus, TestAggregationRule
)
from apps.assessment.forms import AssessmentSchemePolicyForm


class AssessmentPolicyUnitTests(TestCase):
    def setUp(self):
        self.scheme_2022 = AcademicRegulationScheme.objects.create(
            name="VTU 2022 Scheme",
            scheme_year=2022,
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_12_PO,
            issuing_authority="VTU Belagavi",
            source_document_title="VTU 2022 Regulations",
            verification_status="VERIFIED"
        )

    def test_assessment_policy_validation(self):
        # 1. Valid policy
        form = AssessmentSchemePolicyForm(data={
            'name': 'Test Policy',
            'scheme': self.scheme_2022.pk,
            'effective_from': '2022-08-01',
            'max_cie_marks': '50.00',
            'min_cie_passing_marks': '20.00',
            'test_aggregation_rule': TestAggregationRule.BEST_2_OF_3,
            'max_test_component_marks': '30.00',
            'max_aat_component_marks': '20.00',
            'version': 1,
            'is_active': True,
        })
        self.assertTrue(form.is_valid())

        # 2. Invalid: passing marks > max marks
        form_invalid = AssessmentSchemePolicyForm(data={
            'name': 'Invalid Policy',
            'scheme': self.scheme_2022.pk,
            'effective_from': '2022-08-01',
            'max_cie_marks': '50.00',
            'min_cie_passing_marks': '55.00',
            'test_aggregation_rule': TestAggregationRule.BEST_2_OF_3,
            'max_test_component_marks': '30.00',
            'max_aat_component_marks': '20.00',
            'version': 1,
            'is_active': True,
        })
        self.assertFalse(form_invalid.is_valid())
        self.assertIn('min_cie_passing_marks', form_invalid.errors)

        # 3. Invalid: test + aat != max_cie
        form_mismatch = AssessmentSchemePolicyForm(data={
            'name': 'Mismatch Policy',
            'scheme': self.scheme_2022.pk,
            'effective_from': '2022-08-01',
            'max_cie_marks': '50.00',
            'min_cie_passing_marks': '20.00',
            'test_aggregation_rule': TestAggregationRule.BEST_2_OF_3,
            'max_test_component_marks': '25.00',
            'max_aat_component_marks': '20.00', # 25 + 20 != 50
            'version': 1,
            'is_active': True,
        })
        self.assertFalse(form_mismatch.is_valid())
        self.assertIn('max_cie_marks', form_mismatch.errors)

    def test_calculate_cie_scores_best_2_of_3(self):
        policy = AssessmentSchemePolicy.objects.create(
            name="VTU 2022 Scheme CIE",
            scheme=self.scheme_2022,
            effective_from=date(2022, 8, 1),
            max_cie_marks=Decimal('50.00'),
            min_cie_passing_marks=Decimal('20.00'),
            test_aggregation_rule=TestAggregationRule.BEST_2_OF_3,
            max_test_component_marks=Decimal('30.00'),
            max_aat_component_marks=Decimal('20.00'),
            version=1,
            is_active=True
        )

        # Three tests out of 50: [45, 50, 30] -> Best 2 are 50 and 45. Average = 47.50 / 50 -> scaled to 30 = 28.50
        # AAT out of 20: [18] -> 18.00 / 20 -> scaled to 20 = 18.00
        # Total = 28.50 + 18.00 = 46.50
        test_scores = [(Decimal('45.00'), Decimal('50.00')), (Decimal('50.00'), Decimal('50.00')), (Decimal('30.00'), Decimal('50.00'))]
        aat_scores = [(Decimal('18.00'), Decimal('20.00'))]

        tests_scaled, aat_scaled, total_cie, is_passed = policy.calculate_cie_scores(test_scores, aat_scores)
        self.assertEqual(tests_scaled, Decimal('28.50'))
        self.assertEqual(aat_scaled, Decimal('18.00'))
        self.assertEqual(total_cie, Decimal('46.50'))
        self.assertTrue(is_passed)

    def test_calculate_cie_scores_failing_cie(self):
        policy = AssessmentSchemePolicy.objects.create(
            name="VTU 2022 Scheme CIE",
            scheme=self.scheme_2022,
            effective_from=date(2022, 8, 1),
            max_cie_marks=Decimal('50.00'),
            min_cie_passing_marks=Decimal('20.00'),
            test_aggregation_rule=TestAggregationRule.BEST_2_OF_3,
            max_test_component_marks=Decimal('30.00'),
            max_aat_component_marks=Decimal('20.00'),
            version=1,
            is_active=True
        )

        # Three tests out of 50: [10, 12, 8] -> Best 2 are 12 and 10. Avg = 11.00 / 50 -> scaled to 30 = 6.60
        # AAT out of 20: [6] -> 6.00 / 20 -> scaled to 20 = 6.00
        # Total = 6.60 + 6.00 = 12.60 < 20.00
        test_scores = [(Decimal('10.00'), Decimal('50.00')), (Decimal('12.00'), Decimal('50.00')), (Decimal('8.00'), Decimal('50.00'))]
        aat_scores = [(Decimal('6.00'), Decimal('20.00'))]

        tests_scaled, aat_scaled, total_cie, is_passed = policy.calculate_cie_scores(test_scores, aat_scores)
        self.assertEqual(total_cie, Decimal('12.60'))
        self.assertFalse(is_passed)


class AssessmentWorkflowIntegrationTests(TestCase):
    def setUp(self):
        self.client = Client()

        # Users
        self.admin = User.objects.create_user(username='admin_test', password='password123')
        self.admin.profile.role = Role.SUPER_ADMIN
        self.admin.profile.save()

        self.hod = User.objects.create_user(username='hod_test', password='password123')
        self.hod.profile.role = Role.HOD
        self.hod.profile.save()

        self.faculty_user = User.objects.create_user(username='faculty_test', password='password123')
        self.faculty_user.profile.role = Role.FACULTY
        self.faculty_user.profile.save()

        self.student_user = User.objects.create_user(username='student_test', password='password123')
        self.student_user.profile.role = Role.STUDENT
        self.student_user.profile.save()

        # Institutional Structure
        self.inst = Institution.objects.create(name="Apex College of Engineering", code="1VA")
        self.dept = Department.objects.create(institution=self.inst, name="Computer Science & Engineering", code="CSE")
        self.scheme = AcademicRegulationScheme.objects.create(
            name="VTU 2022 Scheme",
            scheme_year=2022,
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_12_PO,
            issuing_authority="VTU Belagavi",
            source_document_title="VTU 2022 Regulations",
            verification_status="VERIFIED"
        )
        self.prog = Program.objects.create(name="B.E. Computer Science", code="CS", department=self.dept)
        self.ay = AcademicYear.objects.create(name="2024-2025", start_date=date(2024, 8, 1), end_date=date(2025, 7, 31), is_current=True)
        self.cohort = Cohort.objects.create(
            name="CSE 2022-2026",
            admission_academic_year=self.ay,
            program=self.prog,
            regulation_scheme=self.scheme,
            expected_graduation_year=2026
        )
        self.sem5 = Semester.objects.create(program=self.prog, number=5, name="5th Semester")
        self.section = Section.objects.create(name="A", cohort=self.cohort, semester=self.sem5, academic_year=self.ay)

        self.faculty = FacultyProfile.objects.create(
            user=self.faculty_user,
            employee_id="EMP-101",
            department=self.dept,
            date_of_joining=date(2020, 1, 1),
            qualification="M.Tech"
        )
        self.student = StudentProfile.objects.create(
            user=self.student_user,
            usn="1RV22CS001",
            program=self.prog,
            cohort=self.cohort,
            current_section=self.section,
            admission_date=date(2022, 9, 1)
        )

        self.course = Course.objects.create(
            department=self.dept,
            scheme=self.scheme,
            code="22CS52",
            title="Computer Networks",
            credits=4,
            total_cie_marks=50,
            total_see_marks=50
        )
        self.offering = CourseOffering.objects.create(
            course=self.course,
            academic_year=self.ay,
            semester=self.sem5,
            section=self.section,
            is_active=True
        )
        FacultyCourseAssignment.objects.create(
            course_offering=self.offering,
            faculty=self.faculty,
            weekly_hours=4
        )
        StudentCourseEnrollment.objects.create(
            course_offering=self.offering,
            student=self.student,
            is_active=True
        )

        # CIE Policy
        self.policy = AssessmentSchemePolicy.objects.create(
            name="VTU 2022 Scheme CIE Regulations",
            scheme=self.scheme,
            effective_from=date(2022, 8, 1),
            max_cie_marks=Decimal('50.00'),
            min_cie_passing_marks=Decimal('20.00'),
            test_aggregation_rule=TestAggregationRule.BEST_2_OF_3,
            max_test_component_marks=Decimal('30.00'),
            max_aat_component_marks=Decimal('20.00'),
            version=1,
            is_active=True
        )

        # Attendance Policy
        self.att_policy = AttendancePolicy.objects.create(
            name="VTU Standard Attendance Policy",
            scheme=self.scheme,
            minimum_percentage_required=Decimal('85.00'),
            condonation_percentage_allowed=Decimal('75.00'),
            effective_from=date(2022, 8, 1),
            count_od_as_present=True,
            is_active=True
        )

    def test_cie_workspace_view(self):
        self.client.login(username='faculty_test', password='password123')
        response = self.client.get(reverse('assessment:workspace'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '22CS52')

    def test_component_creation_and_marks_entry(self):
        self.client.login(username='faculty_test', password='password123')

        # 1. Create Assessment Component
        comp_url = reverse('assessment:component_add', kwargs={'offering_id': self.offering.pk})
        response = self.client.post(comp_url, {
            'course_offering': self.offering.pk,
            'name': 'Internal Assessment Test 1 (IA-1)',
            'component_type': ComponentType.INTERNAL_TEST,
            'max_marks': '50.00',
            'weightage': '30.00',
            'conducted_date': '2024-10-15',
        })
        self.assertEqual(response.status_code, 302)
        comp = AssessmentComponent.objects.get(name='Internal Assessment Test 1 (IA-1)')

        # 2. Enter Marks
        marks_url = reverse('assessment:enter_marks', kwargs={'component_id': comp.pk})
        get_res = self.client.get(marks_url)
        self.assertEqual(get_res.status_code, 200)

        post_res = self.client.post(marks_url, {
            f'marks_{self.student.id}': '44.50',
            f'remarks_{self.student.id}': 'Good analysis',
        })
        self.assertEqual(post_res.status_code, 302)

        mark_rec = StudentAssessmentMark.objects.get(assessment_component=comp, student=self.student)
        self.assertEqual(mark_rec.marks_obtained, Decimal('44.50'))
        self.assertFalse(mark_rec.is_absent)

    def test_calculate_cie_and_attendance_detention(self):
        self.client.login(username='faculty_test', password='password123')

        # Create 1 IA test and 1 AAT component
        comp_test = AssessmentComponent.objects.create(
            course_offering=self.offering,
            name="IA-1",
            component_type=ComponentType.INTERNAL_TEST,
            max_marks=Decimal('50.00'),
            weightage=Decimal('30.00'),
            conducted_date=date(2024, 10, 15)
        )
        comp_aat = AssessmentComponent.objects.create(
            course_offering=self.offering,
            name="AAT-1",
            component_type=ComponentType.ASSIGNMENT_AAT,
            max_marks=Decimal('20.00'),
            weightage=Decimal('20.00'),
            conducted_date=date(2024, 11, 15)
        )

        StudentAssessmentMark.objects.create(
            assessment_component=comp_test,
            student=self.student,
            marks_obtained=Decimal('40.00'),
            entered_by=self.faculty_user
        )
        StudentAssessmentMark.objects.create(
            assessment_component=comp_aat,
            student=self.student,
            marks_obtained=Decimal('18.00'),
            entered_by=self.faculty_user
        )

        # Setup attendance sessions where student attended only 60% (< 75% condonation threshold)
        for d in range(1, 11):
            sess = ClassSession.objects.create(
                course_offering=self.offering,
                faculty=self.faculty,
                section=self.section,
                session_date=date(2024, 9, d),
                hours_conducted=1,
                status=SessionStatus.CONDUCTED,
                attendance_taken=True
            )
            # Present for first 6 sessions, Absent for 4 (60% attendance)
            att_status = AttendanceStatus.PRESENT if d <= 6 else AttendanceStatus.ABSENT
            AttendanceRecord.objects.create(session=sess, student=self.student, status=att_status, recorded_by=self.faculty_user)

        # Trigger Calculate CIE
        calc_url = reverse('assessment:calculate_cie', kwargs={'offering_id': self.offering.pk})
        calc_res = self.client.post(calc_url)
        self.assertEqual(calc_res.status_code, 302)

        cie_rec = CourseCIEConsolidation.objects.get(course_offering=self.offering, student=self.student)
        # Even though CIE is high (40/50 -> 24 test + 18 aat = 42.00 >= 20.00), attendance is 60% < 75% -> NOT eligible!
        self.assertFalse(cie_rec.is_eligible_for_see)

    def test_cie_submission_and_hod_approval(self):
        # 1. Setup CIE record in DRAFT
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
            marks_obtained=Decimal('45.00'),
            entered_by=self.faculty_user
        )
        cie = CourseCIEConsolidation.objects.create(
            course_offering=self.offering,
            student=self.student,
            policy=self.policy,
            tests_scaled_mark=Decimal('27.00'),
            aat_scaled_mark=Decimal('18.00'),
            total_cie_mark=Decimal('45.00'),
            is_eligible_for_see=True,
            status=CIEStatus.DRAFT,
            submitted_by=self.faculty_user
        )

        # Faculty submits CIE
        self.client.login(username='faculty_test', password='password123')
        sub_url = reverse('assessment:submit_cie', kwargs={'offering_id': self.offering.pk})
        sub_res = self.client.post(sub_url)
        self.assertEqual(sub_res.status_code, 302)
        cie.refresh_from_db()
        self.assertEqual(cie.status, CIEStatus.SUBMITTED)

        # HOD approves CIE
        self.client.login(username='hod_test', password='password123')
        app_url = reverse('assessment:approve_cie', kwargs={'offering_id': self.offering.pk})
        app_res = self.client.post(app_url)
        self.assertEqual(app_res.status_code, 302)
        cie.refresh_from_db()
        self.assertEqual(cie.status, CIEStatus.APPROVED)
        self.assertIsNotNone(cie.approved_at)

    def test_student_cie_personal_view(self):
        self.client.login(username='student_test', password='password123')
        response = self.client.get(reverse('assessment:student_cie'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '22CS52')
