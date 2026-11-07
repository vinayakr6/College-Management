"""
Unit tests for faculty profiles, workload assignments, and CSV exports.
"""

from datetime import date
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User
from .models import FacultyProfile, FacultyCourseAssignment, FacultyDesignation, AssignmentRole
from apps.institution.models import Institution, Department, Program, AcademicYear, AcademicRegulationScheme, Semester
from apps.academics.models import Course, CourseOffering
from apps.accounts.models import Role


class FacultyTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.password = "SafePass#2026"

        self.admin = User.objects.create_superuser(username="admin_fac", password=self.password)
        self.admin.profile.role = Role.SUPER_ADMIN
        self.admin.profile.save()

        self.student = User.objects.create_user(username="stud_fac", password=self.password)
        self.student.profile.role = Role.STUDENT
        self.student.profile.save()

        self.inst = Institution.objects.create(name="VTU College", code="1VA")
        self.dept = Department.objects.create(institution=self.inst, name="Computer Science", code="CSE")
        self.prog = Program.objects.create(department=self.dept, name="BE-CSE", code="BE-CSE")
        self.sem = Semester.objects.create(program=self.prog, number=5, name="Semester 5")
        self.ay = AcademicYear.objects.create(name="2025-2026", start_date=date(2025, 8, 1), end_date=date(2026, 7, 31))

        self.scheme = AcademicRegulationScheme.objects.create(
            name="VTU 2022 Scheme",
            scheme_year=2022,
            outcome_framework="12_PO",
            source_document_title="VTU 2022 Scheme"
        )
        self.course = Course.objects.create(
            code="22CS52",
            title="Computer Networks",
            department=self.dept,
            scheme=self.scheme,
            credits=4,
            total_cie_marks=50,
            total_see_marks=50,
            total_marks=100
        )
        self.offering = CourseOffering.objects.create(
            course=self.course,
            academic_year=self.ay,
            semester=self.sem
        )

        # Faculty User
        self.fac_user = User.objects.create_user(
            username="prof_ramesh",
            first_name="Prof. V.",
            last_name="Ramesh",
            email="ramesh@college.edu",
            password=self.password
        )
        self.faculty = FacultyProfile.objects.create(
            user=self.fac_user,
            employee_id="EMP-CSE-012",
            department=self.dept,
            designation=FacultyDesignation.ASSOCIATE_PROF,
            qualification="M.Tech. in CSE",
            date_of_joining=date(2010, 8, 1)
        )

    def test_faculty_course_assignment_and_workload_calculation(self):
        """Assigning course offering adds to weekly teaching hours."""
        self.assertEqual(self.faculty.total_weekly_workload, 0)

        FacultyCourseAssignment.objects.create(
            faculty=self.faculty,
            course_offering=self.offering,
            role=AssignmentRole.PRIMARY,
            weekly_hours=4
        )
        self.assertEqual(self.faculty.total_weekly_workload, 4)

    def test_faculty_csv_export(self):
        """CSV export returns proper CSV content with headers."""
        self.client.login(username="admin_fac", password=self.password)
        response = self.client.get(reverse('faculty:faculty_export_csv'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'text/csv')
        content = response.content.decode('utf-8')
        self.assertIn('Employee ID,Username,Full Name', content)
        self.assertIn('EMP-CSE-012', content)
        self.assertIn('Prof. V. Ramesh', content)

    def test_unauthorized_user_blocked_from_assigning_faculty(self):
        """Student cannot access course assignment (HTTP 403)."""
        self.client.login(username="stud_fac", password=self.password)
        response = self.client.get(reverse('faculty:assignment_create'))
        self.assertEqual(response.status_code, 403)
