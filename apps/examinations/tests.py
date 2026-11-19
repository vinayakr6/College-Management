from datetime import date
from decimal import Decimal
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User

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
    ResultRevisionLog, ResultPublicationState, ResultStatus, ExamType
)


class GradingPolicyUnitTests(TestCase):
    def setUp(self):
        self.scheme_2022 = AcademicRegulationScheme.objects.create(
            name="VTU 2022 Scheme",
            scheme_year=2022,
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_12_PO,
            issuing_authority="VTU Belagavi",
            source_document_title="VTU 2022 Regulations",
            verification_status="VERIFIED"
        )
        self.policy = GradingPolicy.objects.create(
            name="VTU 2022 10-Point Grading Policy",
            scheme=self.scheme_2022,
            effective_from=date(2022, 8, 1),
            min_see_passing_percentage=Decimal('35.00'),
            min_total_passing_percentage=Decimal('40.00'),
            version=1,
            is_active=True
        )

    def test_grade_calculation_o_grade(self):
        # 48 CIE + 46 SEE = 94/100 -> O (Grade Point 10, PASS)
        grade, gp, status, credits = self.policy.calculate_grade(
            cie_marks=Decimal('48.00'),
            see_marks=Decimal('46.00'),
            max_cie=Decimal('50.00'),
            max_see=Decimal('50.00'),
            course_credits=4
        )
        self.assertEqual(grade, 'O')
        self.assertEqual(gp, 10)
        self.assertEqual(status, ResultStatus.PASS)
        self.assertEqual(credits, 4)

    def test_grade_calculation_grades_scale(self):
        cases = [
            (Decimal('42.00'), Decimal('42.00'), 'A+', 9), # 84% -> A+
            (Decimal('36.00'), Decimal('36.00'), 'A', 8),  # 72% -> A
            (Decimal('32.00'), Decimal('32.00'), 'B+', 7), # 64% -> B+
            (Decimal('28.00'), Decimal('29.00'), 'B', 6),  # 57% -> B
            (Decimal('26.00'), Decimal('26.00'), 'C', 5),  # 52% -> C
            (Decimal('22.00'), Decimal('20.00'), 'P', 4),  # 42% -> P
        ]
        for cie, see, expected_grade, expected_gp in cases:
            grade, gp, status, credits = self.policy.calculate_grade(
                cie_marks=cie,
                see_marks=see,
                max_cie=Decimal('50.00'),
                max_see=Decimal('50.00'),
                course_credits=3
            )
            self.assertEqual(grade, expected_grade, f"Failed for {cie} + {see}")
            self.assertEqual(gp, expected_gp)
            self.assertEqual(status, ResultStatus.PASS)
            self.assertEqual(credits, 3)

    def test_grade_calculation_failing_cases(self):
        # 1. Total below 40%: 15 CIE + 18 SEE = 33/100 -> F
        grade, gp, status, credits = self.policy.calculate_grade(
            cie_marks=Decimal('15.00'),
            see_marks=Decimal('18.00'),
            max_cie=Decimal('50.00'),
            max_see=Decimal('50.00'),
            course_credits=4
        )
        self.assertEqual(grade, 'F')
        self.assertEqual(gp, 0)
        self.assertEqual(status, ResultStatus.FAIL)
        self.assertEqual(credits, 0)

        # 2. SEE below 35% threshold: 40 CIE + 15 SEE (15/50 = 30% < 35%) -> F even if total is 55%
        grade_see_fail, gp_see_fail, status_see_fail, credits_see_fail = self.policy.calculate_grade(
            cie_marks=Decimal('40.00'),
            see_marks=Decimal('15.00'),
            max_cie=Decimal('50.00'),
            max_see=Decimal('50.00'),
            course_credits=4
        )
        self.assertEqual(grade_see_fail, 'F')
        self.assertEqual(gp_see_fail, 0)
        self.assertEqual(status_see_fail, ResultStatus.FAIL)
        self.assertEqual(credits_see_fail, 0)

    def test_grade_calculation_absent_and_detained(self):
        # Absent in SEE
        grade_ab, gp_ab, status_ab, cr_ab = self.policy.calculate_grade(
            cie_marks=Decimal('35.00'),
            see_marks=None,
            max_cie=Decimal('50.00'),
            max_see=Decimal('50.00'),
            course_credits=4,
            is_absent=True
        )
        self.assertEqual(grade_ab, 'AB')
        self.assertEqual(gp_ab, 0)
        self.assertEqual(status_ab, ResultStatus.ABSENT)
        self.assertEqual(cr_ab, 0)

        # Detained in CIE
        grade_ne, gp_ne, status_ne, cr_ne = self.policy.calculate_grade(
            cie_marks=Decimal('12.00'),
            see_marks=None,
            max_cie=Decimal('50.00'),
            max_see=Decimal('50.00'),
            course_credits=4,
            is_detained_cie=True
        )
        self.assertEqual(grade_ne, 'NE')
        self.assertEqual(gp_ne, 0)
        self.assertEqual(status_ne, ResultStatus.DETAINED_CIE)
        self.assertEqual(cr_ne, 0)


class ExaminationWorkflowIntegrationTests(TestCase):
    def setUp(self):
        self.client = Client()

        # Users
        self.admin = User.objects.create_user(username='exam_admin', password='password123')
        self.admin.profile.role = Role.SUPER_ADMIN
        self.admin.profile.save()

        self.exam_cell = User.objects.create_user(username='exam_officer', password='password123')
        self.exam_cell.profile.role = Role.EXAM_CELL
        self.exam_cell.profile.save()

        self.hod = User.objects.create_user(username='cse_hod', password='password123')
        self.hod.profile.role = Role.HOD
        self.hod.profile.save()

        self.faculty_user = User.objects.create_user(username='cse_faculty', password='password123')
        self.faculty_user.profile.role = Role.FACULTY
        self.faculty_user.profile.save()

        self.student1_user = User.objects.create_user(username='cse_student1', password='password123')
        self.student1_user.profile.role = Role.STUDENT
        self.student1_user.profile.save()

        self.student2_user = User.objects.create_user(username='cse_student2', password='password123')
        self.student2_user.profile.role = Role.STUDENT
        self.student2_user.profile.save()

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
            employee_id="EMP-CSE-001",
            department=self.dept,
            date_of_joining=date(2020, 1, 1),
            qualification="Ph.D."
        )
        self.student1 = StudentProfile.objects.create(
            user=self.student1_user,
            usn="1RV22CS001",
            program=self.prog,
            cohort=self.cohort,
            current_section=self.section,
            admission_date=date(2022, 9, 1)
        )
        self.student2 = StudentProfile.objects.create(
            user=self.student2_user,
            usn="1RV22CS002",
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
            student=self.student1,
            is_active=True
        )
        StudentCourseEnrollment.objects.create(
            course_offering=self.offering,
            student=self.student2,
            is_active=True
        )

        # Policies
        self.cie_policy = AssessmentSchemePolicy.objects.create(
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
        self.grading_policy = GradingPolicy.objects.create(
            name="VTU 2022 10-Point Absolute Grading Policy",
            scheme=self.scheme,
            effective_from=date(2022, 8, 1),
            min_see_passing_percentage=Decimal('35.00'),
            min_total_passing_percentage=Decimal('40.00'),
            version=1,
            is_active=True
        )

        # CIE Consolidations: student1 passed CIE (42/50), student2 failed CIE (14/50)
        self.cie1 = CourseCIEConsolidation.objects.create(
            course_offering=self.offering,
            student=self.student1,
            policy=self.cie_policy,
            tests_scaled_mark=Decimal('26.00'),
            aat_scaled_mark=Decimal('16.00'),
            total_cie_mark=Decimal('42.00'),
            is_eligible_for_see=True,
            status=CIEStatus.APPROVED,
            submitted_by=self.faculty_user
        )
        self.cie2 = CourseCIEConsolidation.objects.create(
            course_offering=self.offering,
            student=self.student2,
            policy=self.cie_policy,
            tests_scaled_mark=Decimal('8.00'),
            aat_scaled_mark=Decimal('6.00'),
            total_cie_mark=Decimal('14.00'),
            is_eligible_for_see=False, # Detained
            status=CIEStatus.APPROVED,
            submitted_by=self.faculty_user
        )

        # Examination Session
        self.exam_session = ExaminationSession.objects.create(
            academic_year=self.ay,
            name="VTU Odd Semester Regular Examinations - Jan/Feb 2025",
            session_code="VTU-2024-ODD-REG",
            exam_type=ExamType.REGULAR,
            start_date=date(2025, 1, 10),
            end_date=date(2025, 2, 15),
            is_active=True,
            is_results_published=False
        )

    def test_enter_see_marks_and_compute_grades(self):
        self.client.login(username='exam_officer', password='password123')

        url = reverse('examinations:enter_see_marks', kwargs={
            'session_id': self.exam_session.pk,
            'offering_id': self.offering.pk
        })
        get_res = self.client.get(url)
        self.assertEqual(get_res.status_code, 200)

        # Enter raw marks out of 100: student1 gets 80 (scaled to 40)
        post_res = self.client.post(url, {
            f'see_raw_{self.student1.id}': '80.00',
            f'see_raw_{self.student2.id}': '60.00',
        })
        self.assertEqual(post_res.status_code, 302)

        # Check student1 result: 42 CIE + 40 SEE = 82/100 -> A+ grade (GP 9)
        res1 = CourseExamResult.objects.get(examination=self.exam_session, student=self.student1, is_latest=True)
        self.assertEqual(res1.see_scaled_marks, Decimal('40.00'))
        self.assertEqual(res1.total_marks, Decimal('82.00'))
        self.assertEqual(res1.letter_grade, 'A+')
        self.assertEqual(res1.grade_point, 9)
        self.assertEqual(res1.result_status, ResultStatus.PASS)
        self.assertEqual(res1.credits_earned, 4)

        # Check student2 result: detained in CIE -> NE grade, GP 0
        res2 = CourseExamResult.objects.get(examination=self.exam_session, student=self.student2, is_latest=True)
        self.assertEqual(res2.letter_grade, 'NE')
        self.assertEqual(res2.grade_point, 0)
        self.assertEqual(res2.result_status, ResultStatus.DETAINED_CIE)
        self.assertEqual(res2.credits_earned, 0)

    def test_moderation_review_and_versioned_revision_log(self):
        # Create an APPROVED result for student1
        res = CourseExamResult.objects.create(
            examination=self.exam_session,
            course_offering=self.offering,
            student=self.student1,
            cie_consolidation=self.cie1,
            cie_marks=Decimal('42.00'),
            see_raw_marks=Decimal('76.00'),
            see_scaled_marks=Decimal('38.00'),
            total_marks=Decimal('80.00'),
            letter_grade='A+',
            grade_point=9,
            credits_earned=4,
            result_status=ResultStatus.PASS,
            status=ResultPublicationState.APPROVED,
            version=1,
            is_latest=True,
            entered_by=self.exam_cell
        )

        self.client.login(username='cse_hod', password='password123')
        mod_url = reverse('examinations:moderation_review', kwargs={'result_id': res.pk})
        get_res = self.client.get(mod_url)
        self.assertEqual(get_res.status_code, 200)

        # Apply +10.00 moderation marks (total 90 -> O grade)
        post_res = self.client.post(mod_url, {
            'moderation_marks': '10.00',
            'moderation_remarks': 'Awarded grace marks for valuation discrepancy per syndicate rule',
            'status': ResultPublicationState.APPROVED
        })
        self.assertEqual(post_res.status_code, 302)

        # Verify old record is archived
        res.refresh_from_db()
        self.assertFalse(res.is_latest)
        self.assertEqual(res.version, 1)

        # Verify new record is version 2 with O grade
        new_res = CourseExamResult.objects.get(examination=self.exam_session, student=self.student1, is_latest=True)
        self.assertEqual(new_res.version, 2)
        self.assertEqual(new_res.moderation_marks, Decimal('10.00'))
        self.assertEqual(new_res.total_marks, Decimal('90.00'))
        self.assertEqual(new_res.letter_grade, 'O')
        self.assertEqual(new_res.grade_point, 10)

        # Verify immutable revision log was recorded
        log = ResultRevisionLog.objects.get(result=new_res)
        self.assertEqual(log.previous_version, 1)
        self.assertEqual(log.new_version, 2)
        self.assertEqual(log.old_total_marks, Decimal('80.00'))
        self.assertEqual(log.new_total_marks, Decimal('90.00'))
        self.assertEqual(log.old_grade, 'A+')
        self.assertEqual(log.new_grade, 'O')
        self.assertEqual(log.authorized_by, self.hod)

    def test_result_publication_and_student_grade_card(self):
        # Create approved result for student1
        res = CourseExamResult.objects.create(
            examination=self.exam_session,
            course_offering=self.offering,
            student=self.student1,
            cie_consolidation=self.cie1,
            cie_marks=Decimal('42.00'),
            see_scaled_marks=Decimal('40.00'),
            total_marks=Decimal('82.00'),
            letter_grade='A+',
            grade_point=9,
            credits_earned=4,
            result_status=ResultStatus.PASS,
            status=ResultPublicationState.APPROVED,
            version=1,
            is_latest=True,
            entered_by=self.exam_cell
        )

        # 1. Prior to publication: student cannot see unapproved/unpublished results
        self.client.login(username='cse_student1', password='password123')
        card_res_before = self.client.get(reverse('examinations:student_grade_card'))
        self.assertEqual(card_res_before.status_code, 200)
        self.assertNotContains(card_res_before, '82.00')

        # 2. Exam Officer publishes results
        self.client.login(username='exam_officer', password='password123')
        pub_url = reverse('examinations:publish_results', kwargs={'session_id': self.exam_session.pk})
        pub_res = self.client.post(pub_url)
        self.assertEqual(pub_res.status_code, 302)

        res.refresh_from_db()
        self.assertEqual(res.status, ResultPublicationState.PUBLISHED)
        self.assertIsNotNone(res.published_at)

        # 3. Student can now view official grade card with SGPA
        self.client.login(username='cse_student1', password='password123')
        card_res_after = self.client.get(reverse('examinations:student_grade_card'))
        self.assertEqual(card_res_after.status_code, 200)
        self.assertContains(card_res_after, '22CS52')
        self.assertContains(card_res_after, 'A+')
        # SGPA: 4 credits * 9 GP / 4 credits = 9.00
        self.assertContains(card_res_after, '9.0')

    def test_see_eligibility_roster_and_csv_export(self):
        self.client.login(username='exam_officer', password='password123')
        roster_url = reverse('examinations:eligibility_roster')

        # Web view
        res = self.client.get(roster_url)
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, '1RV22CS001')
        self.assertContains(res, 'Eligible for Hall Ticket')
        self.assertContains(res, '1RV22CS002')
        self.assertContains(res, 'Ineligible')

        # CSV export
        csv_res = self.client.get(f"{roster_url}?export=csv")
        self.assertEqual(csv_res.status_code, 200)
        self.assertEqual(csv_res['Content-Type'], 'text/csv')
        self.assertIn('SEE Eligibility Status', csv_res.content.decode('utf-8'))
        self.assertIn('1RV22CS001', csv_res.content.decode('utf-8'))

    def test_marks_ledger_and_csv_export(self):
        CourseExamResult.objects.create(
            examination=self.exam_session,
            course_offering=self.offering,
            student=self.student1,
            cie_consolidation=self.cie1,
            cie_marks=Decimal('42.00'),
            see_scaled_marks=Decimal('40.00'),
            total_marks=Decimal('82.00'),
            letter_grade='A+',
            grade_point=9,
            credits_earned=4,
            result_status=ResultStatus.PASS,
            status=ResultPublicationState.APPROVED,
            version=1,
            is_latest=True,
            entered_by=self.exam_cell
        )

        self.client.login(username='exam_officer', password='password123')
        ledger_url = reverse('examinations:marks_ledger')

        # Web view
        res = self.client.get(ledger_url)
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, '1RV22CS001')

        # CSV export
        csv_res = self.client.get(f"{ledger_url}?export=csv")
        self.assertEqual(csv_res.status_code, 200)
        self.assertEqual(csv_res['Content-Type'], 'text/csv')
        self.assertIn('examination_marks_ledger.csv', csv_res.headers.get('Content-Disposition', ''))
        self.assertIn('1RV22CS001', csv_res.content.decode('utf-8'))

    def test_role_security_restrictions(self):
        # Student cannot access SEE marks entry or moderation
        self.client.login(username='cse_student1', password='password123')
        see_url = reverse('examinations:enter_see_marks', kwargs={'session_id': self.exam_session.pk, 'offering_id': self.offering.pk})
        res = self.client.get(see_url)
        self.assertEqual(res.status_code, 403)

        ledger_url = reverse('examinations:marks_ledger')
        res_ledger = self.client.get(ledger_url)
        self.assertEqual(res_ledger.status_code, 403)
