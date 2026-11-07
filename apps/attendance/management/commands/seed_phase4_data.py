"""
Management command to seed realistic Phase 4 synthetic data:
- Academic Calendar Events (VTU instructional timeline, CIE tests, SEE exams, holidays)
- Daily period bell schedules / TimeSlots (Monday to Saturday)
- Non-colliding Timetable entries for Section 5th Sem A and 1st Sem A
- Configurable Attendance Policies (VTU 85% mandatory / 75% condonation)
- Conducted Class Sessions with authentic syllabus topic coverage
- Attendance Records (Present, Absent, On-Duty)
- Sample Attendance Correction Request workflow
"""

from datetime import date, time, timedelta
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from apps.institution.models import AcademicYear, Semester, Section, AcademicRegulationScheme
from apps.academics.models import CourseOffering, Course
from apps.faculty.models import FacultyProfile
from apps.students.models import StudentProfile, StudentCourseEnrollment
from apps.timetable.models import AcademicCalendarEvent, AcademicCalendarEventType, TimeSlot, TimetableEntry, DayOfWeek
from apps.attendance.models import (
    AttendancePolicy, ClassSession, AttendanceRecord,
    AttendanceCorrectionRequest, AttendanceStatus, SessionType, SessionStatus, CorrectionStatus
)


class Command(BaseCommand):
    help = "Seed realistic Phase 4 data (Timetable, Calendar, Sessions, Attendance, Policies)"

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("Seeding Phase 4 Timetable & Attendance data..."))

        # 1. Fetch Core References
        ay = AcademicYear.objects.filter(is_current=True).first() or AcademicYear.objects.first()
        if not ay:
            self.stdout.write(self.style.ERROR("No Academic Year found. Run Phase 2 and 3 seeds first."))
            return

        scheme_2022 = AcademicRegulationScheme.objects.filter(scheme_year=2022).first()
        scheme_2025 = AcademicRegulationScheme.objects.filter(scheme_year=2025).first()

        faculty_rajesh = FacultyProfile.objects.filter(employee_id='EMP-CSE-012').first()
        faculty_sneha = FacultyProfile.objects.filter(employee_id='EMP-CSE-018').first()
        faculty_arun = FacultyProfile.objects.filter(employee_id='EMP-CSE-001').first()

        offering_cn = CourseOffering.objects.filter(course__code='22CS52').first()
        offering_c = CourseOffering.objects.filter(course__code='25CS101').first()
        sem5 = Semester.objects.filter(number=5).first()

        admin_user = User.objects.filter(username='admin').first() or User.objects.first()

        # 2. Seed Time Slots (Periods 1 to 6 + Lunch Interval for Mon-Fri; Periods 1-4 for Sat)
        self.stdout.write("  Creating bell schedule time slots...")
        slot_defs = [
            (1, time(9, 0), time(10, 0), False, "Period 1 (09:00 - 10:00)"),
            (2, time(10, 0), time(11, 0), False, "Period 2 (10:00 - 11:00)"),
            (3, time(11, 15), time(12, 15), False, "Period 3 (11:15 - 12:15)"),
            (4, time(12, 15), time(13, 15), False, "Period 4 (12:15 - 13:15)"),
            (5, time(13, 15), time(14, 0), True, "Lunch Break (13:15 - 14:00)"),
            (6, time(14, 0), time(15, 0), False, "Period 5 (14:00 - 15:00)"),
            (7, time(15, 0), time(16, 0), False, "Period 6 (15:00 - 16:00)"),
        ]

        created_slots_count = 0
        for day in [DayOfWeek.MONDAY, DayOfWeek.TUESDAY, DayOfWeek.WEDNESDAY, DayOfWeek.THURSDAY, DayOfWeek.FRIDAY]:
            for snum, start_t, end_t, is_lunch, lbl in slot_defs:
                slot, created = TimeSlot.objects.get_or_create(
                    day_of_week=day,
                    slot_number=snum,
                    defaults={
                        'start_time': start_t,
                        'end_time': end_t,
                        'is_recess_or_lunch': is_lunch,
                        'label': lbl,
                    }
                )
                if created:
                    created_slots_count += 1

        # Saturday slots
        for snum, start_t, end_t, is_lunch, lbl in slot_defs[:4]:
            slot, created = TimeSlot.objects.get_or_create(
                day_of_week=DayOfWeek.SATURDAY,
                slot_number=snum,
                defaults={
                    'start_time': start_t,
                    'end_time': end_t,
                    'is_recess_or_lunch': False,
                    'label': lbl,
                }
            )
            if created:
                created_slots_count += 1

        self.stdout.write(self.style.SUCCESS(f"  Created/verified bell schedule slots ({created_slots_count} new)."))

        # 3. Seed Academic Calendar Events
        self.stdout.write("  Seeding academic calendar events...")
        calendar_events = [
            {
                'academic_year': ay,
                'semester': sem5,
                'event_type': AcademicCalendarEventType.INSTRUCTION_START,
                'title': 'Commencement of Odd Semester Classes (5th & 7th Sem)',
                'start_date': date(2024, 9, 2),
                'end_date': date(2024, 9, 2),
                'is_instructional_day': True,
                'circular_number': 'VTU/ACA/2024-25/1042',
                'description': 'Commencement of instructional classes as per VTU Academic Calendar.'
            },
            {
                'academic_year': ay,
                'semester': None,
                'event_type': AcademicCalendarEventType.HOLIDAY,
                'title': 'Gandhi Jayanti',
                'start_date': date(2024, 10, 2),
                'end_date': date(2024, 10, 2),
                'is_instructional_day': False,
                'circular_number': 'GOV/GAZ/2024/08',
                'description': 'National Holiday.'
            },
            {
                'academic_year': ay,
                'semester': sem5,
                'event_type': AcademicCalendarEventType.CIE_1,
                'title': 'Continuous Internal Evaluation 1 (CIE-1)',
                'start_date': date(2024, 10, 21),
                'end_date': date(2024, 10, 24),
                'is_instructional_day': True,
                'circular_number': 'APEX/EXAM/2024/CIE1',
                'description': 'Internal assessment covering Modules 1 and 2.'
            },
            {
                'academic_year': ay,
                'semester': None,
                'event_type': AcademicCalendarEventType.HOLIDAY,
                'title': 'Kannada Rajyotsava',
                'start_date': date(2024, 11, 1),
                'end_date': date(2024, 11, 1),
                'is_instructional_day': False,
                'circular_number': 'GOV/GAZ/2024/11',
                'description': 'State Holiday.'
            },
            {
                'academic_year': ay,
                'semester': sem5,
                'event_type': AcademicCalendarEventType.CIE_2,
                'title': 'Continuous Internal Evaluation 2 (CIE-2)',
                'start_date': date(2024, 11, 25),
                'end_date': date(2024, 11, 28),
                'is_instructional_day': True,
                'circular_number': 'APEX/EXAM/2024/CIE2',
                'description': 'Internal assessment covering Modules 3 and 4.'
            },
            {
                'academic_year': ay,
                'semester': sem5,
                'event_type': AcademicCalendarEventType.INSTRUCTION_END,
                'title': 'Last Working Day of Semester (Odd Sem)',
                'start_date': date(2025, 1, 10),
                'end_date': date(2025, 1, 10),
                'is_instructional_day': True,
                'circular_number': 'VTU/ACA/2024-25/1042',
                'description': 'Completion of instructional syllabus and closure of attendance rolls.'
            },
            {
                'academic_year': ay,
                'semester': sem5,
                'event_type': AcademicCalendarEventType.SEE_THEORY,
                'title': 'VTU Semester End Theory Examinations (SEE)',
                'start_date': date(2025, 1, 27),
                'end_date': date(2025, 2, 15),
                'is_instructional_day': False,
                'circular_number': 'VTU/EXAM/2024-25/309',
                'description': 'University Semester End Examinations for regular and backlog courses.'
            },
        ]

        for edata in calendar_events:
            AcademicCalendarEvent.objects.get_or_create(
                academic_year=edata['academic_year'],
                title=edata['title'],
                start_date=edata['start_date'],
                defaults=edata
            )
        self.stdout.write(self.style.SUCCESS(f"  Seeded {len(calendar_events)} academic calendar events."))

        # 4. Seed Attendance Policies
        self.stdout.write("  Seeding attendance calculation policies...")
        policy_vtu, _ = AttendancePolicy.objects.get_or_create(
            name="VTU Standard Attendance Policy (85% Mandatory / 75% Condonation)",
            defaults={
                'scheme': scheme_2022,
                'effective_from': date(2022, 8, 1),
                'minimum_percentage_required': Decimal('85.00'),
                'condonation_percentage_allowed': Decimal('75.00'),
                'count_od_as_present': True,
                'is_active': True,
            }
        )

        policy_2025, _ = AttendancePolicy.objects.get_or_create(
            name="VTU 2025 Regulation Scheme Attendance Policy",
            defaults={
                'scheme': scheme_2025,
                'effective_from': date(2025, 8, 1),
                'minimum_percentage_required': Decimal('85.00'),
                'condonation_percentage_allowed': Decimal('75.00'),
                'count_od_as_present': True,
                'is_active': True,
            }
        )

        # Global fallback policy
        policy_global, _ = AttendancePolicy.objects.get_or_create(
            name="Institutional General Attendance Policy",
            scheme=None,
            defaults={
                'effective_from': date(2020, 1, 1),
                'minimum_percentage_required': Decimal('85.00'),
                'condonation_percentage_allowed': Decimal('75.00'),
                'count_od_as_present': True,
                'is_active': True,
            }
        )

        # 5. Seed Timetable Entries (Non-Colliding)
        self.stdout.write("  Seeding non-colliding timetable entries...")
        offering_se = CourseOffering.objects.filter(course__code='22CS51').first()
        offering_cn = CourseOffering.objects.filter(course__code='22CS52').first()
        offering_c = CourseOffering.objects.filter(course__code='25CS101').first()
        sem5 = Semester.objects.filter(number=5).first()

        slot_mon_1 = TimeSlot.objects.filter(day_of_week=DayOfWeek.MONDAY, slot_number=1).first()
        slot_mon_2 = TimeSlot.objects.filter(day_of_week=DayOfWeek.MONDAY, slot_number=2).first()
        slot_tue_1 = TimeSlot.objects.filter(day_of_week=DayOfWeek.TUESDAY, slot_number=1).first()
        slot_wed_2 = TimeSlot.objects.filter(day_of_week=DayOfWeek.WEDNESDAY, slot_number=2).first()
        slot_thu_3 = TimeSlot.objects.filter(day_of_week=DayOfWeek.THURSDAY, slot_number=3).first()

        timetable_records = []
        if offering_cn and faculty_rajesh and offering_cn.section and slot_mon_1:
            timetable_records.append({
                'academic_year': ay,
                'semester': offering_cn.semester,
                'section': offering_cn.section,
                'course_offering': offering_cn,
                'faculty': faculty_rajesh,
                'time_slot': slot_mon_1,
                'room_number': 'LH-301'
            })

        if offering_cn and faculty_rajesh and offering_cn.section and slot_wed_2:
            timetable_records.append({
                'academic_year': ay,
                'semester': offering_cn.semester,
                'section': offering_cn.section,
                'course_offering': offering_cn,
                'faculty': faculty_rajesh,
                'time_slot': slot_wed_2,
                'room_number': 'LH-301'
            })

        # 1st sem class in LH-102 at slot_mon_2 and slot_thu_3
        if offering_c and faculty_sneha and offering_c.section and slot_mon_2:
            timetable_records.append({
                'academic_year': ay,
                'semester': offering_c.semester,
                'section': offering_c.section,
                'course_offering': offering_c,
                'faculty': faculty_sneha,
                'time_slot': slot_mon_2,
                'room_number': 'LH-102'
            })

        if offering_c and faculty_sneha and offering_c.section and slot_thu_3:
            timetable_records.append({
                'academic_year': ay,
                'semester': offering_c.semester,
                'section': offering_c.section,
                'course_offering': offering_c,
                'faculty': faculty_sneha,
                'time_slot': slot_thu_3,
                'room_number': 'LH-102'
            })

        for tr in timetable_records:
            TimetableEntry.objects.get_or_create(
                academic_year=tr['academic_year'],
                time_slot=tr['time_slot'],
                section=tr['section'],
                defaults=tr
            )
        self.stdout.write(self.style.SUCCESS(f"  Seeded {len(timetable_records)} conflict-free timetable entries."))

        # 6. Seed Class Sessions and Attendance Records
        self.stdout.write("  Seeding conducted sessions and student registers...")
        if offering_cn and faculty_rajesh:
            topics = [
                ("2024-09-09", "Introduction to Computer Networks, OSI Model vs TCP/IP Protocol Architecture."),
                ("2024-09-12", "Physical Layer: Transmission Media, Bandwidth, Multiplexing, and Switching techniques."),
                ("2024-09-16", "Data Link Layer: Framing, Error Detection (CRC, Checksum), and Flow Control mechanisms."),
                ("2024-09-19", "Medium Access Control: CSMA/CD, Ethernet standards, and Wireless LAN 802.11."),
                ("2024-09-23", "Network Layer: IPv4 Addressing, Subnetting, Classless Addressing (CIDR)."),
                ("2024-09-26", "Routing Protocols: Distance Vector Routing (RIP) and Link State Routing (OSPF)."),
                ("2024-09-30", "IPv6 Architecture, Transition strategies from IPv4 to IPv6."),
                ("2024-10-07", "Transport Layer: UDP protocol structure, TCP three-way handshake and connection state."),
                ("2024-10-14", "TCP Congestion Control: Slow start, Congestion avoidance, Fast retransmit."),
                ("2024-10-17", "Application Layer: DNS hierarchy, HTTP/HTTPS operation, and Socket Programming."),
            ]

            enrolled_students = StudentCourseEnrollment.objects.filter(
                course_offering=offering_cn,
                is_active=True
            ).select_related('student')

            created_sessions = []
            for sdate_str, topic in topics:
                sdate = date.fromisoformat(sdate_str)
                session, created = ClassSession.objects.get_or_create(
                    course_offering=offering_cn,
                    session_date=sdate,
                    defaults={
                        'faculty': faculty_rajesh,
                        'section': offering_cn.section,
                        'time_slot': slot_mon_1,
                        'session_type': SessionType.THEORY,
                        'hours_conducted': 1,
                        'topic_covered': topic,
                        'status': SessionStatus.CONDUCTED,
                        'attendance_taken': True,
                    }
                )
                created_sessions.append(session)

                # Populate attendance records for each enrolled student
                for idx, enr in enumerate(enrolled_students):
                    student = enr.student

                    # Vary attendance status realistically:
                    # Student 1 (1VA22CS001): 90% attendance (9 present, 1 absent on session 4)
                    # Student 2 (1VA22CS045): 80% attendance (8 present, 1 OD on session 6, 1 absent on session 2)
                    if idx == 0:
                        status = AttendanceStatus.ABSENT if sdate_str == "2024-09-19" else AttendanceStatus.PRESENT
                    elif idx == 1:
                        if sdate_str == "2024-09-12":
                            status = AttendanceStatus.ABSENT
                        elif sdate_str == "2024-09-26":
                            status = AttendanceStatus.ON_DUTY
                        else:
                            status = AttendanceStatus.PRESENT
                    else:
                        status = AttendanceStatus.PRESENT

                    AttendanceRecord.objects.get_or_create(
                        session=session,
                        student=student,
                        defaults={
                            'status': status,
                            'remarks': 'Sports OD' if status == AttendanceStatus.ON_DUTY else '',
                            'recorded_by': admin_user,
                        }
                    )

            self.stdout.write(self.style.SUCCESS(f"  Seeded {len(created_sessions)} conducted sessions for 22CS52."))

            # 7. Seed Sample Attendance Correction Request
            first_session = created_sessions[0]
            first_record = first_session.attendance_records.first()
            if first_record:
                corr, created = AttendanceCorrectionRequest.objects.get_or_create(
                    attendance_record=first_record,
                    defaults={
                        'requested_by': faculty_rajesh.user,
                        'original_status': first_record.status,
                        'proposed_status': AttendanceStatus.ON_DUTY,
                        'reason': 'Student was representing the college in VTU Inter-Collegiate Chess Championship; Sports Dean sanctioned OD letter enclosed.',
                        'status': CorrectionStatus.PENDING,
                    }
                )
                if created:
                    self.stdout.write(self.style.SUCCESS(f"  Created pending attendance correction request #{corr.id}."))

        self.stdout.write(self.style.SUCCESS("Phase 4 synthetic data seeding completed successfully!"))
