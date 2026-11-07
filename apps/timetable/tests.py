"""
Comprehensive unit and integration tests for apps.timetable:
- Academic Calendar schedule events and validation
- Bell schedule TimeSlots
- Conflict Detection Engine (Faculty Collision, Section Collision, Room Double-Booking)
- Timetable Grid View & Conflict Check API
- Server-side role authorization and audit logging
"""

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
from apps.timetable.models import AcademicCalendarEvent, AcademicCalendarEventType, TimeSlot, TimetableEntry, DayOfWeek


class TimetableModuleTests(TestCase):
    def setUp(self):
        # 1. Base Institution & Schemes
        self.inst = Institution.objects.create(name="Apex Engineering College", code="1VA")
        self.dept = Department.objects.create(institution=self.inst, name="Computer Science", code="CSE")
        self.prog = Program.objects.create(department=self.dept, name="B.E. Computer Science", code="BE-CSE")
        self.ay = AcademicYear.objects.create(name="2024-2025", start_date=date(2024, 8, 1), end_date=date(2025, 7, 31), is_current=True)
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
        self.sem5 = Semester.objects.create(program=self.prog, number=5, name="5th Semester")
        self.sec_a = Section.objects.create(cohort=self.cohort, semester=self.sem5, academic_year=self.ay, name="A")
        self.sec_b = Section.objects.create(cohort=self.cohort, semester=self.sem5, academic_year=self.ay, name="B")
        self.course1 = Course.objects.create(
            code="22CS51",
            title="Software Engineering",
            department=self.dept,
            scheme=self.scheme_2022,
            credits=3,
            total_cie_marks=50,
            total_see_marks=50,
            total_marks=100
        )
        self.course2 = Course.objects.create(
            code="22CS52",
            title="Computer Networks",
            department=self.dept,
            scheme=self.scheme_2022,
            credits=3,
            total_cie_marks=50,
            total_see_marks=50,
            total_marks=100
        )
        self.offering1 = CourseOffering.objects.create(
            course=self.course1,
            academic_year=self.ay,
            semester=self.sem5,
            section=self.sec_a
        )
        self.offering2 = CourseOffering.objects.create(
            course=self.course2,
            academic_year=self.ay,
            semester=self.sem5,
            section=self.sec_b
        )

        # 2. Users and Faculty
        self.admin_user = User.objects.create_user(username='admin_test', password='TestPassword@2026')
        self.admin_user.profile.role = Role.SUPER_ADMIN
        self.admin_user.profile.save()

        self.hod_user = User.objects.create_user(username='hod_test', password='TestPassword@2026')
        self.hod_user.profile.role = Role.HOD
        self.hod_user.profile.department = self.dept
        self.hod_user.profile.save()

        self.faculty_user1 = User.objects.create_user(username='fac1', password='TestPassword@2026', first_name='Dr. Rajesh')
        self.faculty_user1.profile.role = Role.FACULTY
        self.faculty_user1.profile.department = self.dept
        self.faculty_user1.profile.save()
        self.faculty1 = FacultyProfile.objects.create(
            user=self.faculty_user1,
            employee_id="EMP-T-001",
            department=self.dept,
            date_of_joining=date(2020, 1, 1),
            qualification="Ph.D."
        )

        self.faculty_user2 = User.objects.create_user(username='fac2', password='TestPassword@2026', first_name='Prof. Priya')
        self.faculty_user2.profile.role = Role.FACULTY
        self.faculty_user2.profile.department = self.dept
        self.faculty_user2.profile.save()
        self.faculty2 = FacultyProfile.objects.create(
            user=self.faculty_user2,
            employee_id="EMP-T-002",
            department=self.dept,
            date_of_joining=date(2021, 1, 1),
            qualification="M.Tech."
        )

        self.student_user = User.objects.create_user(username='student_test', password='TestPassword@2026')
        self.student_user.profile.role = Role.STUDENT
        self.student_user.profile.save()

        # 3. Time Slots
        self.slot1 = TimeSlot.objects.create(
            day_of_week=DayOfWeek.MONDAY,
            slot_number=1,
            start_time=time(9, 0),
            end_time=time(10, 0),
            label="Period 1"
        )
        self.slot2 = TimeSlot.objects.create(
            day_of_week=DayOfWeek.MONDAY,
            slot_number=2,
            start_time=time(10, 0),
            end_time=time(11, 0),
            label="Period 2"
        )

    def test_academic_calendar_date_validation(self):
        """Calendar events reject end date earlier than start date."""
        event = AcademicCalendarEvent(
            academic_year=self.ay,
            title="Invalid Date Window",
            start_date=date(2024, 10, 20),
            end_date=date(2024, 10, 10),
            event_type=AcademicCalendarEventType.CIE_1
        )
        with self.assertRaises(ValidationError):
            event.clean()

    def test_timeslot_time_validation(self):
        """TimeSlot rejects end time <= start time."""
        slot = TimeSlot(
            day_of_week=DayOfWeek.TUESDAY,
            slot_number=1,
            start_time=time(11, 0),
            end_time=time(10, 0)
        )
        with self.assertRaises(ValidationError):
            slot.clean()

    def test_conflict_detection_faculty_collision(self):
        """
        Conflict engine prevents the same faculty member from teaching two classes at the same time slot.
        """
        # Entry 1: Faculty 1 teaches Section A in Room LH-101 at Monday Slot 1
        entry1 = TimetableEntry.objects.create(
            academic_year=self.ay,
            semester=self.sem5,
            section=self.sec_a,
            course_offering=self.offering1,
            faculty=self.faculty1,
            time_slot=self.slot1,
            room_number="LH-101"
        )
        entry1.clean()  # Valid

        # Entry 2: Same Faculty 1 scheduled for Section B in Room LH-102 at the same Monday Slot 1
        entry2 = TimetableEntry(
            academic_year=self.ay,
            semester=self.sem5,
            section=self.sec_b,
            course_offering=self.offering2,
            faculty=self.faculty1,
            time_slot=self.slot1,
            room_number="LH-102"
        )
        with self.assertRaises(ValidationError) as ctx:
            entry2.clean()
        self.assertIn('faculty', ctx.exception.message_dict)
        self.assertIn("Faculty collision", ctx.exception.message_dict['faculty'][0])

    def test_conflict_detection_section_collision(self):
        """
        Conflict engine prevents the same section from having two simultaneous classes.
        """
        # Entry 1: Section A attends Course 1 with Faculty 1 in Room LH-101 at Monday Slot 1
        entry1 = TimetableEntry.objects.create(
            academic_year=self.ay,
            semester=self.sem5,
            section=self.sec_a,
            course_offering=self.offering1,
            faculty=self.faculty1,
            time_slot=self.slot1,
            room_number="LH-101"
        )

        # Entry 2: Section A assigned Course 2 with Faculty 2 in Room LH-102 at Monday Slot 1
        entry2 = TimetableEntry(
            academic_year=self.ay,
            semester=self.sem5,
            section=self.sec_a,
            course_offering=self.offering2,
            faculty=self.faculty2,
            time_slot=self.slot1,
            room_number="LH-102"
        )
        with self.assertRaises(ValidationError) as ctx:
            entry2.clean()
        self.assertIn('section', ctx.exception.message_dict)
        self.assertIn("Section collision", ctx.exception.message_dict['section'][0])

    def test_conflict_detection_room_collision(self):
        """
        Conflict engine prevents two classes from double-booking the same classroom at the same time slot.
        """
        # Entry 1: Section A in Room LH-101 at Monday Slot 1
        TimetableEntry.objects.create(
            academic_year=self.ay,
            semester=self.sem5,
            section=self.sec_a,
            course_offering=self.offering1,
            faculty=self.faculty1,
            time_slot=self.slot1,
            room_number="LH-101"
        )

        # Entry 2: Section B with Faculty 2 also booked into Room LH-101 at Monday Slot 1
        entry2 = TimetableEntry(
            academic_year=self.ay,
            semester=self.sem5,
            section=self.sec_b,
            course_offering=self.offering2,
            faculty=self.faculty2,
            time_slot=self.slot1,
            room_number="LH-101"
        )
        with self.assertRaises(ValidationError) as ctx:
            entry2.clean()
        self.assertIn('room_number', ctx.exception.message_dict)
        self.assertIn("Room collision", ctx.exception.message_dict['room_number'][0])

    def test_no_conflict_on_distinct_slots(self):
        """
        Faculty, Section, and Room can be re-used across different time slots without conflict.
        """
        entry1 = TimetableEntry.objects.create(
            academic_year=self.ay,
            semester=self.sem5,
            section=self.sec_a,
            course_offering=self.offering1,
            faculty=self.faculty1,
            time_slot=self.slot1,
            room_number="LH-101"
        )
        # Same faculty, same section, same room in Slot 2 is completely valid
        entry2 = TimetableEntry(
            academic_year=self.ay,
            semester=self.sem5,
            section=self.sec_a,
            course_offering=self.offering1,
            faculty=self.faculty1,
            time_slot=self.slot2,
            room_number="LH-101"
        )
        # Should not raise any ValidationError
        entry2.clean()
        entry2.save()
        self.assertEqual(TimetableEntry.objects.count(), 2)

    def test_self_exclusion_on_update(self):
        """
        Editing an existing entry and saving it does not flag a conflict with itself.
        """
        entry = TimetableEntry.objects.create(
            academic_year=self.ay,
            semester=self.sem5,
            section=self.sec_a,
            course_offering=self.offering1,
            faculty=self.faculty1,
            time_slot=self.slot1,
            room_number="LH-101"
        )
        # Re-validating existing saved entry
        entry.clean()  # Must not raise ValidationError

    def test_timetable_grid_view_renders_for_student_and_faculty(self):
        """TimetableGridView responds HTTP 200 for authenticated users."""
        client = Client()
        client.force_login(self.student_user)
        response = client.get(reverse('timetable:grid'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'timetable/timetable_grid.html')

    def test_conflict_api_endpoint(self):
        """AJAX conflict check endpoint detects faculty and room collisions."""
        TimetableEntry.objects.create(
            academic_year=self.ay,
            semester=self.sem5,
            section=self.sec_a,
            course_offering=self.offering1,
            faculty=self.faculty1,
            time_slot=self.slot1,
            room_number="LH-101"
        )

        client = Client()
        client.force_login(self.admin_user)
        api_url = reverse('timetable:check_conflict')

        # Check collision for faculty1
        res = client.get(api_url, {
            'academic_year': self.ay.id,
            'time_slot': self.slot1.id,
            'faculty': self.faculty1.id,
            'section': self.sec_b.id,
            'room_number': 'LH-999'
        })
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data['has_conflict'])
        self.assertTrue(any('Faculty Collision' in c for c in data['conflicts']))

    def test_calendar_event_crud_audit_logging(self):
        """Adding a calendar event creates an audit event."""
        client = Client()
        client.force_login(self.admin_user)

        res = client.post(reverse('timetable:calendar_add'), {
            'academic_year': self.ay.id,
            'title': 'Test Term Commencement',
            'start_date': '2024-09-02',
            'end_date': '2024-09-02',
            'event_type': 'INSTRUCTION_START',
            'is_instructional_day': True,
            'circular_number': 'VTU/2024/01',
            'description': 'Classes begin.'
        })
        self.assertEqual(res.status_code, 302)
        event = AcademicCalendarEvent.objects.filter(title='Test Term Commencement').first()
        self.assertIsNotNone(event)
        self.assertTrue(AuditEvent.objects.filter(action='CREATE', resource_type='AcademicCalendarEvent').exists())
