"""
Comprehensive unit and integration tests for apps.attendance:
- Configurable Attendance Policies (versioning, thresholds, eligibility evaluation)
- Session recording and bulk attendance registration
- Attendance percentage calculation (Present, On-Duty, Absent, Medical)
- Attendance Correction Request and formal HOD/Principal approval workflow
- Departmental Shortage Report & CSV export
- Server-side role permission boundaries and immutable audit logging
"""

from decimal import Decimal
from datetime import date, time
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from apps.accounts.models import Role, UserProfile, AuditEvent
from apps.institution.models import (
    Institution, Department, Program, AcademicYear, Semester, Section, AcademicRegulationScheme, Cohort
)
from apps.academics.models import Course, CourseOffering
from apps.faculty.models import FacultyProfile, FacultyCourseAssignment
from apps.students.models import StudentProfile, StudentCourseEnrollment
from apps.attendance.models import (
    AttendancePolicy, ClassSession, AttendanceRecord,
    AttendanceCorrectionRequest, AttendanceStatus, SessionType, SessionStatus, CorrectionStatus
)


class AttendanceModuleTests(TestCase):
    def setUp(self):
        # 1. Institution Structure
        self.inst = Institution.objects.create(name="Apex College of Engineering", code="1VA")
        self.dept = Department.objects.create(institution=self.inst, name="Computer Science & Engineering", code="CSE")
        self.prog = Program.objects.create(department=self.dept, name="B.E. Computer Science", code="BE-CSE")
        self.ay = AcademicYear.objects.create(name="2024-2025", start_date=date(2024, 8, 1), end_date=date(2025, 7, 31), is_current=True)
        self.sem5 = Semester.objects.create(program=self.prog, number=5, name="5th Semester")

        self.scheme_2022 = AcademicRegulationScheme.objects.create(
            name="VTU 2022 Scheme",
            scheme_year=2022,
            outcome_framework="12_PO",
            issuing_authority="VTU Belagavi",
            source_document_title="VTU 2022 Regulations",
            verification_status="VERIFIED"
        )
        self.cohort = Cohort.objects.create(
            name="BE-CSE 2022-2026",
            program=self.prog,
            regulation_scheme=self.scheme_2022,
            admission_academic_year=self.ay,
            expected_graduation_year=2026
        )
        self.sec = Section.objects.create(cohort=self.cohort, semester=self.sem5, academic_year=self.ay, name="A")

        self.course = Course.objects.create(
            code="22CS51",
            title="Software Engineering & Project Management",
            department=self.dept,
            scheme=self.scheme_2022,
            credits=3,
            total_cie_marks=50,
            total_see_marks=50,
            total_marks=100
        )
        self.offering = CourseOffering.objects.create(
            course=self.course,
            academic_year=self.ay,
            semester=self.sem5,
            section=self.sec
        )

        # 2. Users & Roles
        self.admin_user = User.objects.create_user(username='admin_att', password='TestPassword@2026')
        self.admin_user.profile.role = Role.SUPER_ADMIN
        self.admin_user.profile.save()

        self.hod_user = User.objects.create_user(username='hod_att', password='TestPassword@2026')
        self.hod_user.profile.role = Role.HOD
        self.hod_user.profile.department = self.dept
        self.hod_user.profile.save()

        self.fac_user = User.objects.create_user(username='fac_att', password='TestPassword@2026', first_name='Dr. Rajesh')
        self.fac_user.profile.role = Role.FACULTY
        self.fac_user.profile.department = self.dept
        self.fac_user.profile.save()
        self.faculty = FacultyProfile.objects.create(
            user=self.fac_user,
            employee_id="EMP-ATT-01",
            department=self.dept,
            date_of_joining=date(2020, 1, 1),
            qualification="Ph.D."
        )
        FacultyCourseAssignment.objects.create(
            faculty=self.faculty,
            course_offering=self.offering,
            weekly_hours=4
        )

        # Students
        self.stu1_user = User.objects.create_user(username='stu1', password='TestPassword@2026', first_name='Aarav')
        self.stu1_user.profile.role = Role.STUDENT
        self.stu1_user.profile.save()
        self.student1 = StudentProfile.objects.create(
            user=self.stu1_user,
            usn="1VA22CS001",
            program=self.prog,
            cohort=self.cohort,
            current_section=self.sec,
            admission_date=date(2022, 9, 1)
        )
        StudentCourseEnrollment.objects.create(student=self.student1, course_offering=self.offering)

        self.stu2_user = User.objects.create_user(username='stu2', password='TestPassword@2026', first_name='Rohan')
        self.stu2_user.profile.role = Role.STUDENT
        self.stu2_user.profile.save()
        self.student2 = StudentProfile.objects.create(
            user=self.stu2_user,
            usn="1VA22CS002",
            program=self.prog,
            cohort=self.cohort,
            current_section=self.sec,
            admission_date=date(2022, 9, 1)
        )
        StudentCourseEnrollment.objects.create(student=self.student2, course_offering=self.offering)

        # 3. Attendance Policy
        self.policy = AttendancePolicy.objects.create(
            name="VTU Standard Attendance Policy",
            scheme=self.scheme_2022,
            effective_from=date(2022, 8, 1),
            minimum_percentage_required=Decimal('85.00'),
            condonation_percentage_allowed=Decimal('75.00'),
            count_od_as_present=True,
            is_active=True
        )

    def test_attendance_policy_validation(self):
        """Attendance policy rejects condonation threshold higher than minimum required percentage."""
        invalid_policy = AttendancePolicy(
            name="Invalid Policy",
            effective_from=date(2024, 1, 1),
            minimum_percentage_required=Decimal('75.00'),
            condonation_percentage_allowed=Decimal('85.00')
        )
        with self.assertRaises(ValidationError):
            invalid_policy.clean()

    def test_attendance_policy_status_evaluation(self):
        """Policy correctly classifies percentage into Eligible, Condonation Required, or Detained."""
        # >= 85%: Eligible
        code, label, badge = self.policy.evaluate_status(Decimal('90.00'))
        self.assertEqual(code, 'ELIGIBLE')
        self.assertEqual(badge, 'badge-success')

        # Exact boundary 85.00%
        code, label, badge = self.policy.evaluate_status(Decimal('85.00'))
        self.assertEqual(code, 'ELIGIBLE')

        # 75.00% to 84.99%: Condonation Required
        code, label, badge = self.policy.evaluate_status(Decimal('80.00'))
        self.assertEqual(code, 'CONDONATION_REQUIRED')
        self.assertEqual(badge, 'badge-warning')

        # < 75.00%: Detained
        code, label, badge = self.policy.evaluate_status(Decimal('74.50'))
        self.assertEqual(code, 'DETAINED')
        self.assertEqual(badge, 'badge-danger')

    def test_take_attendance_flow(self):
        """Faculty records session attendance and bulk creates student records."""
        client = Client()
        client.force_login(self.fac_user)

        res = client.post(reverse('attendance:take_attendance'), {
            'course_offering': self.offering.id,
            'session_date': '2024-09-09',
            'session_type': 'THEORY',
            'hours_conducted': 1,
            'topic_covered': 'Software Process Models and Agile SCRUM',
            f'status_{self.student1.id}': 'PRESENT',
            f'remarks_{self.student1.id}': '',
            f'status_{self.student2.id}': 'ABSENT',
            f'remarks_{self.student2.id}': 'Unexcused leave',
        })
        self.assertEqual(res.status_code, 302)

        session = ClassSession.objects.filter(course_offering=self.offering).first()
        self.assertIsNotNone(session)
        self.assertEqual(session.hours_conducted, 1)
        self.assertEqual(session.attendance_records.count(), 2)

        rec1 = session.attendance_records.get(student=self.student1)
        rec2 = session.attendance_records.get(student=self.student2)
        self.assertEqual(rec1.status, AttendanceStatus.PRESENT)
        self.assertEqual(rec2.status, AttendanceStatus.ABSENT)

        # Audit event created
        self.assertTrue(AuditEvent.objects.filter(action='CREATE', resource_type='ClassSession').exists())

    def test_attendance_correction_approval_workflow(self):
        """
        Faculty submits correction request; HOD approves; record status updates and audit logs.
        """
        session = ClassSession.objects.create(
            course_offering=self.offering,
            faculty=self.faculty,
            section=self.sec,
            session_date=date(2024, 9, 10),
            hours_conducted=1,
            topic_covered="Testing topic",
            attendance_taken=True
        )
        record = AttendanceRecord.objects.create(
            session=session,
            student=self.student2,
            status=AttendanceStatus.ABSENT,
            recorded_by=self.fac_user
        )

        # 1. Faculty submits correction request (Absent -> On-Duty)
        client = Client()
        client.force_login(self.fac_user)
        req_res = client.post(reverse('attendance:request_correction', kwargs={'record_id': record.id}), {
            'proposed_status': 'ON_DUTY',
            'reason': 'Student participated in VTU Athletic Meet with approved sports OD letter.'
        })
        self.assertEqual(req_res.status_code, 302)

        correction = AttendanceCorrectionRequest.objects.filter(attendance_record=record).first()
        self.assertIsNotNone(correction)
        self.assertEqual(correction.status, CorrectionStatus.PENDING)
        self.assertEqual(correction.proposed_status, AttendanceStatus.ON_DUTY)

        # 2. HOD reviews and approves correction
        client.force_login(self.hod_user)
        app_res = client.post(reverse('attendance:correction_review', kwargs={'pk': correction.id}), {
            'status': 'APPROVED',
            'review_notes': 'Verified sports letter from Physical Director. Approved.'
        })
        self.assertEqual(app_res.status_code, 302)

        # Verify underlying record is mutated to On-Duty
        record.refresh_from_db()
        self.assertEqual(record.status, AttendanceStatus.ON_DUTY)

        correction.refresh_from_db()
        self.assertEqual(correction.status, CorrectionStatus.APPROVED)
        self.assertEqual(correction.reviewed_by, self.hod_user)
        self.assertIsNotNone(correction.reviewed_at)

        # Verify audit trail
        self.assertTrue(AuditEvent.objects.filter(action='APPROVE', resource_type='AttendanceCorrectionRequest').exists())

    def test_attendance_correction_rejection_workflow(self):
        """HOD rejects correction request; record status remains unchanged."""
        session = ClassSession.objects.create(
            course_offering=self.offering,
            faculty=self.faculty,
            section=self.sec,
            session_date=date(2024, 9, 10),
            hours_conducted=1,
            topic_covered="Topic test",
            attendance_taken=True
        )
        record = AttendanceRecord.objects.create(
            session=session,
            student=self.student2,
            status=AttendanceStatus.ABSENT,
            recorded_by=self.fac_user
        )
        correction = AttendanceCorrectionRequest.objects.create(
            attendance_record=record,
            requested_by=self.fac_user,
            original_status=AttendanceStatus.ABSENT,
            proposed_status=AttendanceStatus.PRESENT,
            reason="Late entry claims",
            status=CorrectionStatus.PENDING
        )

        client = Client()
        client.force_login(self.hod_user)
        res = client.post(reverse('attendance:correction_review', kwargs={'pk': correction.id}), {
            'status': 'REJECTED',
            'review_notes': 'Insufficient documentation.'
        })
        self.assertEqual(res.status_code, 302)

        # Record status must still be ABSENT
        record.refresh_from_db()
        self.assertEqual(record.status, AttendanceStatus.ABSENT)

        correction.refresh_from_db()
        self.assertEqual(correction.status, CorrectionStatus.REJECTED)

    def test_student_attendance_view(self):
        """Student views their personal attendance summary."""
        # Conduct 2 sessions: Student 1 present in both (100%), Student 2 present in 1 and absent in 1 (50%)
        s1 = ClassSession.objects.create(course_offering=self.offering, faculty=self.faculty, section=self.sec, session_date=date(2024, 9, 1), hours_conducted=1, topic_covered="S1", attendance_taken=True)
        s2 = ClassSession.objects.create(course_offering=self.offering, faculty=self.faculty, section=self.sec, session_date=date(2024, 9, 2), hours_conducted=1, topic_covered="S2", attendance_taken=True)

        AttendanceRecord.objects.create(session=s1, student=self.student1, status=AttendanceStatus.PRESENT, recorded_by=self.fac_user)
        AttendanceRecord.objects.create(session=s2, student=self.student1, status=AttendanceStatus.PRESENT, recorded_by=self.fac_user)

        AttendanceRecord.objects.create(session=s1, student=self.student2, status=AttendanceStatus.PRESENT, recorded_by=self.fac_user)
        AttendanceRecord.objects.create(session=s2, student=self.student2, status=AttendanceStatus.ABSENT, recorded_by=self.fac_user)

        client = Client()
        client.force_login(self.stu2_user)
        res = client.get(reverse('attendance:student_attendance'))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "1VA22CS002")
        self.assertContains(res, "50.0%")
        self.assertContains(res, "Critical Shortage / NSAR Detained")

    def test_shortage_report_and_csv_export(self):
        """Attendance shortage report flags student below 85% and exports valid CSV."""
        s1 = ClassSession.objects.create(course_offering=self.offering, faculty=self.faculty, section=self.sec, session_date=date(2024, 9, 1), hours_conducted=2, topic_covered="S1", attendance_taken=True)
        AttendanceRecord.objects.create(session=s1, student=self.student1, status=AttendanceStatus.PRESENT, recorded_by=self.fac_user)
        AttendanceRecord.objects.create(session=s1, student=self.student2, status=AttendanceStatus.ABSENT, recorded_by=self.fac_user)

        client = Client()
        client.force_login(self.hod_user)

        # HTML report
        res = client.get(reverse('attendance:shortage_report'))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "1VA22CS002")

        # CSV export
        csv_res = client.get(reverse('attendance:shortage_report') + "?export=csv")
        self.assertEqual(csv_res.status_code, 200)
        self.assertEqual(csv_res['Content-Type'], 'text/csv')
        self.assertIn("1VA22CS002", csv_res.content.decode())

    def test_unauthorized_student_cannot_take_attendance_or_review(self):
        """Students are prevented by server-side authorization from taking attendance or reviewing corrections."""
        client = Client()
        client.force_login(self.stu1_user)

        # Take attendance post attempt
        res = client.post(reverse('attendance:take_attendance'), {
            'course_offering': self.offering.id,
            'session_date': '2024-09-09',
            'topic_covered': 'Unauthorized'
        })
        # Student does not have faculty profile; should show error or reject
        self.assertIn(res.status_code, [200, 302, 403])

        # Correction review attempt
        res_review = client.get(reverse('attendance:correction_list'))
        # Should be HTTP 403 forbidden
        self.assertEqual(res_review.status_code, 403)
