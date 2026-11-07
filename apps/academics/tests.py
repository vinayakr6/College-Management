"""
Unit tests for curriculum, course catalogue, and course offerings.
"""

from datetime import date
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from .models import Course, CourseOffering, CourseType
from apps.institution.models import (
    Institution, Department, Program, AcademicYear,
    AcademicRegulationScheme, OutcomeFrameworkType, Semester
)
from apps.accounts.models import Role


class AcademicsTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.password = "SafePass#2026"

        self.admin = User.objects.create_superuser(username="admin_acad", password=self.password)
        self.admin.profile.role = Role.SUPER_ADMIN
        self.admin.profile.save()

        self.student = User.objects.create_user(username="stud_acad", password=self.password)
        self.student.profile.role = Role.STUDENT
        self.student.profile.save()

        self.inst = Institution.objects.create(name="VTU College", code="1VA")
        self.dept = Department.objects.create(institution=self.inst, name="Computer Science", code="CSE")
        self.prog = Program.objects.create(department=self.dept, name="BE-CSE", code="BE-CSE")
        self.sem = Semester.objects.create(program=self.prog, number=3, name="Semester 3")
        self.ay = AcademicYear.objects.create(name="2025-2026", start_date=date(2025, 8, 1), end_date=date(2026, 7, 31))

        self.scheme_2022 = AcademicRegulationScheme.objects.create(
            name="VTU 2022 Scheme",
            scheme_year=2022,
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_12_PO,
            source_document_title="VTU 2022 Scheme"
        )

        self.scheme_2025 = AcademicRegulationScheme.objects.create(
            name="VTU 2025 Scheme",
            scheme_year=2025,
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_11_PO,
            source_document_title="VTU 2025 Scheme"
        )

    def test_course_creation_and_po_framework_inheritance(self):
        """Course inherits outcome framework (11 vs 12) from its governing scheme."""
        course_12 = Course.objects.create(
            code="21CS32",
            title="Data Structures",
            department=self.dept,
            scheme=self.scheme_2022,
            credits=4,
            total_cie_marks=50,
            total_see_marks=50,
            total_marks=100
        )
        self.assertEqual(course_12.po_count, 12)
        self.assertEqual(course_12.outcome_framework, OutcomeFrameworkType.FRAMEWORK_12_PO)

        course_11 = Course.objects.create(
            code="25CS101",
            title="Python Programming",
            department=self.dept,
            scheme=self.scheme_2025,
            credits=4,
            total_cie_marks=50,
            total_see_marks=50,
            total_marks=100
        )
        self.assertEqual(course_11.po_count, 11)
        self.assertEqual(course_11.outcome_framework, OutcomeFrameworkType.FRAMEWORK_11_PO)

    def test_course_marks_validation(self):
        """CIE + SEE must equal total marks."""
        invalid_course = Course(
            code="22CS99",
            title="Invalid Marks Course",
            department=self.dept,
            scheme=self.scheme_2022,
            total_cie_marks=50,
            total_see_marks=50,
            total_marks=120  # Incorrect sum
        )
        with self.assertRaises(ValidationError):
            invalid_course.clean()

    def test_unauthorized_user_cannot_create_course(self):
        """Student is blocked from creating course (HTTP 403)."""
        self.client.login(username="stud_acad", password=self.password)
        response = self.client.get(reverse('academics:course_create'))
        self.assertEqual(response.status_code, 403)

    def test_course_offering_and_detail_view(self):
        """Course offerings render in course detail view."""
        self.client.login(username="admin_acad", password=self.password)
        course = Course.objects.create(
            code="22CS51",
            title="Software Engineering",
            department=self.dept,
            scheme=self.scheme_2022,
            credits=3,
            total_cie_marks=50,
            total_see_marks=50,
            total_marks=100
        )
        offering = CourseOffering.objects.create(
            course=course,
            academic_year=self.ay,
            semester=self.sem
        )
        response = self.client.get(reverse('academics:course_detail', kwargs={'pk': course.pk}))
        self.assertEqual(response.status_code, 200)
        self.assertIn("Software Engineering", response.content.decode('utf-8'))
        self.assertIn("2025-2026", response.content.decode('utf-8'))
