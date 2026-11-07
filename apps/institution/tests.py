"""
Unit and integration tests for Institution Structure, VTU Regulation Schemes,
11-PO / 12-PO Coexistence, and Server-side Authorization.
"""

from datetime import date
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from .models import (
    Institution, Department, DepartmentType, Program, DegreeLevel,
    AcademicYear, AcademicRegulationScheme, OutcomeFrameworkType,
    VerificationStatus, Cohort, Semester, Section
)
from apps.accounts.models import Role, AuditEvent


class InstitutionAndSchemeTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.password = "ValidPass#2026"

        # Users
        self.admin = User.objects.create_superuser(username="admin_inst", password=self.password)
        self.admin.profile.role = Role.SUPER_ADMIN
        self.admin.profile.save()

        self.faculty = User.objects.create_user(username="prof_inst", password=self.password)
        self.faculty.profile.role = Role.FACULTY
        self.faculty.profile.save()

        self.student = User.objects.create_user(username="stud_inst", password=self.password)
        self.student.profile.role = Role.STUDENT
        self.student.profile.save()

        # Apex Institution
        self.inst = Institution.objects.create(
            name="VTU Affiliated College of Engineering",
            code="1VA",
            university_affiliation="Visvesvaraya Technological University",
            established_year=1997
        )

        # Department & Program
        self.dept = Department.objects.create(
            institution=self.inst,
            name="Computer Science & Engineering",
            code="CSE",
            department_type=DepartmentType.ENGINEERING
        )

        self.prog = Program.objects.create(
            department=self.dept,
            name="B.E. in Computer Science & Engineering",
            code="BE-CSE",
            degree_level=DegreeLevel.UNDERGRADUATE,
            duration_years=4,
            total_semesters=8
        )

        # Academic Years
        self.ay_2022 = AcademicYear.objects.create(
            name="2022-2023",
            start_date=date(2022, 8, 1),
            end_date=date(2023, 7, 31)
        )
        self.ay_2025 = AcademicYear.objects.create(
            name="2025-2026",
            start_date=date(2025, 8, 1),
            end_date=date(2026, 7, 31),
            is_current=True
        )

        # 12-PO Scheme (Pre-2025)
        self.scheme_2022 = AcademicRegulationScheme.objects.create(
            name="VTU 2022 Scheme",
            scheme_year=2022,
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_12_PO,
            total_credits_required=160,
            source_document_title="VTU 2022 Scheme Regulations",
            source_document_ref_no="VTU/BGM/2022/100",
            verification_status=VerificationStatus.VERIFIED
        )

        # 11-PO Scheme (2025 Scheme Onwards)
        self.scheme_2025 = AcademicRegulationScheme.objects.create(
            name="VTU 2025 Scheme",
            scheme_year=2025,
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_11_PO,
            total_credits_required=160,
            source_document_title="VTU 2025 Scheme Regulations",
            source_document_ref_no="VTU/BGM/2025/01",
            verification_status=VerificationStatus.DRAFT
        )

    def test_11po_and_12po_clean_coexistence(self):
        """
        Both 11-PO and 12-PO schemes must coexist in the database simultaneously.
        """
        schemes = AcademicRegulationScheme.objects.all()
        self.assertEqual(schemes.count(), 2)

        # Pre-2025 scheme has 12 POs
        self.assertEqual(self.scheme_2022.po_count, 12)
        self.assertEqual(self.scheme_2022.outcome_framework, OutcomeFrameworkType.FRAMEWORK_12_PO)

        # 2025 scheme has 11 POs
        self.assertEqual(self.scheme_2025.po_count, 11)
        self.assertEqual(self.scheme_2025.outcome_framework, OutcomeFrameworkType.FRAMEWORK_11_PO)

    def test_scheme_validation_enforces_framework_rules(self):
        """
        2025+ scheme cannot be saved with 12 POs, and pre-2025 scheme cannot be saved with 11 POs.
        """
        invalid_2025 = AcademicRegulationScheme(
            name="Invalid 2025 Scheme",
            scheme_year=2025,
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_12_PO,
            source_document_title="Test"
        )
        with self.assertRaises(ValidationError):
            invalid_2025.clean()

        invalid_pre_2025 = AcademicRegulationScheme(
            name="Invalid 2022 Scheme",
            scheme_year=2022,
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_11_PO,
            source_document_title="Test"
        )
        with self.assertRaises(ValidationError):
            invalid_pre_2025.clean()

    def test_cohort_preserves_scheme_and_framework(self):
        """
        A cohort retains its scheme permanently.
        Pre-2025 cohort has 12 POs, 2025 cohort has 11 POs.
        """
        cohort_2022 = Cohort.objects.create(
            program=self.prog,
            admission_academic_year=self.ay_2022,
            name="BE-CSE 2022-2026 Batch",
            regulation_scheme=self.scheme_2022,
            expected_graduation_year=2026
        )

        cohort_2025 = Cohort.objects.create(
            program=self.prog,
            admission_academic_year=self.ay_2025,
            name="BE-CSE 2025-2029 Batch",
            regulation_scheme=self.scheme_2025,
            expected_graduation_year=2029
        )

        self.assertEqual(cohort_2022.po_count, 12)
        self.assertEqual(cohort_2025.po_count, 11)
        self.assertEqual(cohort_2022.regulation_scheme.name, "VTU 2022 Scheme")
        self.assertEqual(cohort_2025.regulation_scheme.name, "VTU 2025 Scheme")

    def test_scheme_verification_workflow(self):
        """
        Authorizing verification changes verification_status to VERIFIED and records audit.
        """
        self.client.login(username="admin_inst", password=self.password)
        response = self.client.post(
            reverse('institution:scheme_verify', kwargs={'pk': self.scheme_2025.pk}),
            {'remarks': 'Officially verified against VTU syndicate circular.'},
            follow=True
        )
        self.assertEqual(response.status_code, 200)

        self.scheme_2025.refresh_from_db()
        self.assertEqual(self.scheme_2025.verification_status, VerificationStatus.VERIFIED)
        self.assertEqual(self.scheme_2025.verified_by, self.admin)
        self.assertEqual(self.scheme_2025.verification_date, date.today())

        # Verify audit log
        audit = AuditEvent.objects.filter(action='SCHEME_VERIFIED', resource_id=str(self.scheme_2025.pk)).first()
        self.assertIsNotNone(audit)
        self.assertIn("Certified regulation scheme", audit.details)

    def test_unauthorized_user_blocked_from_managing_schemes(self):
        """
        Student or Faculty must be denied access (HTTP 403) when attempting to create/verify schemes.
        """
        self.client.login(username="stud_inst", password=self.password)

        # Attempt to access scheme creation
        response = self.client.get(reverse('institution:scheme_create'))
        self.assertEqual(response.status_code, 403)

        # Attempt to verify scheme
        response = self.client.post(
            reverse('institution:scheme_verify', kwargs={'pk': self.scheme_2025.pk}),
            {'remarks': 'Unauthorized attempt'}
        )
        self.assertEqual(response.status_code, 403)

    def test_faculty_can_view_schemes_and_cohorts(self):
        """
        Faculty has authorized read access to inspect schemes, departments, and cohorts.
        """
        self.client.login(username="prof_inst", password=self.password)

        response = self.client.get(reverse('institution:scheme_list'))
        self.assertEqual(response.status_code, 200)

        response = self.client.get(reverse('institution:department_list'))
        self.assertEqual(response.status_code, 200)

        response = self.client.get(reverse('institution:cohort_list'))
        self.assertEqual(response.status_code, 200)
