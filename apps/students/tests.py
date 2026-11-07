"""
Unit and integration tests for student records, enrollment, 11-PO/12-PO coexistence,
and safe CSV import/export.
"""

from datetime import date
from io import BytesIO
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User
from .models import StudentProfile, StudentCourseEnrollment, AdmissionQuota, EnrollmentStatus
from apps.institution.models import (
    Institution, Department, Program, AcademicYear,
    AcademicRegulationScheme, Cohort, Semester, OutcomeFrameworkType
)
from apps.academics.models import Course, CourseOffering
from apps.accounts.models import Role, AuditEvent


class StudentTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.password = "SafePass#2026"

        self.admin = User.objects.create_superuser(username="admin_stud", password=self.password)
        self.admin.profile.role = Role.SUPER_ADMIN
        self.admin.profile.save()

        self.student_user = User.objects.create_user(username="stud_view", password=self.password)
        self.student_user.profile.role = Role.STUDENT
        self.student_user.profile.save()

        self.inst = Institution.objects.create(name="VTU College", code="1VA")
        self.dept = Department.objects.create(institution=self.inst, name="Computer Science", code="CSE")
        self.prog = Program.objects.create(department=self.dept, name="BE-CSE", code="BE-CSE")
        self.sem = Semester.objects.create(program=self.prog, number=1, name="Semester 1")

        self.ay_2022 = AcademicYear.objects.create(name="2022-2023", start_date=date(2022, 8, 1), end_date=date(2023, 7, 31))
        self.ay_2025 = AcademicYear.objects.create(name="2025-2026", start_date=date(2025, 8, 1), end_date=date(2026, 7, 31))

        # 12-PO Scheme & Cohort
        self.scheme_2022 = AcademicRegulationScheme.objects.create(
            name="VTU 2022 Scheme",
            scheme_year=2022,
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_12_PO,
            source_document_title="VTU 2022 Scheme"
        )
        self.cohort_2022 = Cohort.objects.create(
            program=self.prog,
            admission_academic_year=self.ay_2022,
            name="BE-CSE 2022-2026 Batch",
            regulation_scheme=self.scheme_2022,
            expected_graduation_year=2026
        )

        # 11-PO Scheme & Cohort
        self.scheme_2025 = AcademicRegulationScheme.objects.create(
            name="VTU 2025 Scheme",
            scheme_year=2025,
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_11_PO,
            source_document_title="VTU 2025 Scheme"
        )
        self.cohort_2025 = Cohort.objects.create(
            program=self.prog,
            admission_academic_year=self.ay_2025,
            name="BE-CSE 2025-2029 Batch",
            regulation_scheme=self.scheme_2025,
            expected_graduation_year=2029
        )

    def test_student_permanent_scheme_and_framework_inheritance(self):
        """Student permanently inherits the outcome framework (11 vs 12) from their cohort."""
        # 12-PO Student
        u1 = User.objects.create_user(username="stud_12", password=self.password)
        s1 = StudentProfile.objects.create(
            user=u1, usn="1VA22CS001", program=self.prog,
            cohort=self.cohort_2022, admission_date=date(2022, 9, 1)
        )
        self.assertEqual(s1.po_count, 12)
        self.assertEqual(s1.regulation_scheme.name, "VTU 2022 Scheme")
        self.assertEqual(s1.outcome_framework, OutcomeFrameworkType.FRAMEWORK_12_PO)

        # 11-PO Student
        u2 = User.objects.create_user(username="stud_11", password=self.password)
        s2 = StudentProfile.objects.create(
            user=u2, usn="1VA25CS001", program=self.prog,
            cohort=self.cohort_2025, admission_date=date(2025, 8, 1)
        )
        self.assertEqual(s2.po_count, 11)
        self.assertEqual(s2.regulation_scheme.name, "VTU 2025 Scheme")
        self.assertEqual(s2.outcome_framework, OutcomeFrameworkType.FRAMEWORK_11_PO)

        # Both coexist cleanly in the database
        self.assertEqual(StudentProfile.objects.count(), 2)

    def test_student_csv_export(self):
        """Student CSV export contains USN, Scheme, and PO count."""
        u = User.objects.create_user(username="stud_exp", password=self.password)
        StudentProfile.objects.create(
            user=u, usn="1VA22CS099", program=self.prog,
            cohort=self.cohort_2022, admission_date=date(2022, 9, 1)
        )

        self.client.login(username="admin_stud", password=self.password)
        response = self.client.get(reverse('students:student_export_csv'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'text/csv')
        content = response.content.decode('utf-8')
        self.assertIn('USN,Username,First Name', content)
        self.assertIn('1VA22CS099', content)
        self.assertIn('VTU 2022 Scheme', content)
        self.assertIn('12', content)

    def test_student_csv_import_dry_run_does_not_commit(self):
        """Dry-run validation reports validity without adding records to database."""
        self.client.login(username="admin_stud", password=self.password)
        csv_data = (
            "USN,First Name,Last Name,Email,Program Code,Cohort Batch,Admission Date\n"
            "1VA25CS088,Tarun,Verma,tarun@vtu.edu,BE-CSE,BE-CSE 2025-2029 Batch,2025-08-20\n"
        )
        file = BytesIO(csv_data.encode('utf-8'))
        file.name = "test_import.csv"

        response = self.client.post(reverse('students:student_import_csv'), {
            'csv_file': file,
            'dry_run': True
        })
        self.assertEqual(response.status_code, 200)

        # Should NOT be in DB
        self.assertFalse(StudentProfile.objects.filter(usn="1VA25CS088").exists())
        self.assertIn("Dry-run preview completed", response.content.decode('utf-8'))

    def test_student_csv_import_commit_creates_records_and_audit(self):
        """Non-dry-run import commits records, links cohort & scheme, and writes audit log."""
        self.client.login(username="admin_stud", password=self.password)
        csv_data = (
            "USN,First Name,Last Name,Email,Program Code,Cohort Batch,Admission Date\n"
            "1VA25CS099,Sanjay,Kumar,sanjay@vtu.edu,BE-CSE,BE-CSE 2025-2029 Batch,2025-08-20\n"
        )
        file = BytesIO(csv_data.encode('utf-8'))
        file.name = "real_import.csv"

        response = self.client.post(reverse('students:student_import_csv'), {
            'csv_file': file,
            'dry_run': False
        })
        self.assertEqual(response.status_code, 200)

        # Verify created in DB
        student = StudentProfile.objects.filter(usn="1VA25CS099").first()
        self.assertIsNotNone(student)
        self.assertEqual(student.cohort, self.cohort_2025)
        self.assertEqual(student.po_count, 11)

        # Verify audit log
        audit = AuditEvent.objects.filter(action='STUDENT_BULK_IMPORT').first()
        self.assertIsNotNone(audit)
        self.assertIn("real_import.csv", audit.details)

    def test_unauthorized_user_cannot_import_students(self):
        """Student cannot access student import form (HTTP 403)."""
        self.client.login(username="stud_view", password=self.password)
        response = self.client.get(reverse('students:student_import_csv'))
        self.assertEqual(response.status_code, 403)
