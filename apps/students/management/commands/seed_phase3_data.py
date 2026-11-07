"""
Management command to seed Phase 3 data: VTU courses, faculty profiles,
course offerings, teaching assignments, and student records across 11-PO and 12-PO schemes.
"""

from datetime import date
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from apps.institution.models import (
    Department, Program, AcademicYear, AcademicRegulationScheme,
    Cohort, Semester, Section
)
from apps.academics.models import Course, CourseOffering, CourseType
from apps.faculty.models import FacultyProfile, FacultyCourseAssignment, FacultyDesignation, AssignmentRole
from apps.students.models import StudentProfile, StudentCourseEnrollment, AdmissionQuota, EnrollmentStatus, EnrollmentType
from apps.accounts.models import Role, AuditEvent


class Command(BaseCommand):
    help = 'Seeds Phase 3 curriculum courses, faculty profiles, and student records.'

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("Seeding Phase 3 Curriculum, Faculty, and Students..."))

        admin_user = User.objects.filter(is_superuser=True).first()
        cse_dept = Department.objects.get(code='CSE')
        prog_cse = Program.objects.get(code='BE-CSE')
        ay_current = AcademicYear.objects.get(name='2025-2026')

        scheme_2022 = AcademicRegulationScheme.objects.get(name='VTU 2022 Scheme')
        scheme_2025 = AcademicRegulationScheme.objects.get(name='VTU 2025 Scheme')

        cohort_2022 = Cohort.objects.get(name='BE-CSE 2022-2026 Batch')
        cohort_2025 = Cohort.objects.get(name='BE-CSE 2025-2029 Batch')

        sec_2022_a = Section.objects.filter(cohort=cohort_2022, name='A').first()
        sec_2025_a = Section.objects.filter(cohort=cohort_2025, name='A').first()

        # 1. Seed VTU Courses
        # A. Under 2022 Scheme (12-PO framework)
        courses_2022 = [
            {
                'code': '21CS32', 'title': 'Data Structures and Applications',
                'course_type': CourseType.PCC, 'credits': 4,
                'lecture_hours': 3, 'tutorial_hours': 0, 'practical_hours': 2,
                'total_cie_marks': 50, 'total_see_marks': 50, 'total_marks': 100,
                'syllabus_summary': 'Arrays, Stacks, Queues, Linked Lists, Trees, Graphs, Sorting algorithms.'
            },
            {
                'code': '22CS51', 'title': 'Software Engineering & Project Management',
                'course_type': CourseType.PCC, 'credits': 3,
                'lecture_hours': 3, 'tutorial_hours': 0, 'practical_hours': 0,
                'total_cie_marks': 50, 'total_see_marks': 50, 'total_marks': 100,
                'syllabus_summary': 'Agile processes, Requirements engineering, System design, Testing and DevSecOps.'
            },
            {
                'code': '22CS52', 'title': 'Computer Networks',
                'course_type': CourseType.IPCC, 'credits': 4,
                'lecture_hours': 3, 'tutorial_hours': 0, 'practical_hours': 2,
                'total_cie_marks': 50, 'total_see_marks': 50, 'total_marks': 100,
                'syllabus_summary': 'OSI model, TCP/IP protocol suite, Routing algorithms, Socket programming.'
            },
        ]
        created_courses_2022 = []
        for c_data in courses_2022:
            c, _ = Course.objects.get_or_create(
                code=c_data['code'],
                scheme=scheme_2022,
                defaults={**c_data, 'department': cse_dept}
            )
            created_courses_2022.append(c)
            self.stdout.write(f"  Course (12 POs): {c.code} - {c.title}")

        # B. Under 2025 Scheme (11-PO framework)
        courses_2025 = [
            {
                'code': '25CS101', 'title': 'Problem Solving with Python Programming',
                'course_type': CourseType.IPCC, 'credits': 4,
                'lecture_hours': 3, 'tutorial_hours': 0, 'practical_hours': 2,
                'total_cie_marks': 50, 'total_see_marks': 50, 'total_marks': 100,
                'syllabus_summary': 'Python fundamentals, Data structures, Functional programming, NumPy, Object-oriented design.'
            },
            {
                'code': '25CS102', 'title': 'Fundamentals of Computing & Digital Logic',
                'course_type': CourseType.PCC, 'credits': 4,
                'lecture_hours': 3, 'tutorial_hours': 1, 'practical_hours': 0,
                'total_cie_marks': 50, 'total_see_marks': 50, 'total_marks': 100,
                'syllabus_summary': 'Number systems, Boolean algebra, Combinational logic, CPU architecture basics.'
            },
        ]
        created_courses_2025 = []
        for c_data in courses_2025:
            c, _ = Course.objects.get_or_create(
                code=c_data['code'],
                scheme=scheme_2025,
                defaults={**c_data, 'department': cse_dept}
            )
            created_courses_2025.append(c)
            self.stdout.write(f"  Course (11 POs): {c.code} - {c.title}")

        # 2. Seed Faculty Profiles
        faculty_specs = [
            {
                'username': 'faculty_vr',
                'emp_id': 'EMP-CSE-012',
                'first': 'Prof. V.',
                'last': 'Ramesh',
                'email': 'faculty.vr@vtu-college.edu',
                'desig': FacultyDesignation.ASSOCIATE_PROF,
                'qual': 'M.Tech. in Computer Science',
                'doj': date(2010, 8, 1),
                'spec': 'Computer Networks, Cloud Infrastructure, Lab Automation',
                'is_hod': False
            },
            {
                'username': 'hod_cse',
                'emp_id': 'EMP-CSE-001',
                'first': 'Dr. Ramesh',
                'last': 'Babu',
                'email': 'hod.cse@vtu-college.edu',
                'desig': FacultyDesignation.PROFESSOR,
                'qual': 'Ph.D. in Computer Science & Engineering',
                'doj': date(2005, 6, 15),
                'spec': 'Algorithms, Data Structures, Outcome-Based Education',
                'is_hod': True
            },
            {
                'username': 'faculty_sowmya',
                'emp_id': 'EMP-CSE-018',
                'first': 'Dr. Sowmya',
                'last': 'Rao',
                'email': 'sowmya.rao@vtu-college.edu',
                'desig': FacultyDesignation.ASSISTANT_PROF,
                'qual': 'Ph.D. in Artificial Intelligence',
                'doj': date(2018, 7, 20),
                'spec': 'Python Programming, Machine Learning, Data Analytics',
                'is_hod': False
            },
        ]

        faculty_records = {}
        for f_data in faculty_specs:
            user, created = User.objects.get_or_create(
                username=f_data['username'],
                defaults={
                    'first_name': f_data['first'],
                    'last_name': f_data['last'],
                    'email': f_data['email']
                }
            )
            if created or not user.has_usable_password():
                user.set_password('CollegeAdmin@2026')
                user.save()

            user.profile.role = Role.HOD if f_data['is_hod'] else Role.FACULTY
            user.profile.employee_or_usn = f_data['emp_id']
            user.profile.department = cse_dept
            user.profile.save()

            fac_prof, _ = FacultyProfile.objects.get_or_create(
                user=user,
                defaults={
                    'employee_id': f_data['emp_id'],
                    'department': cse_dept,
                    'designation': f_data['desig'],
                    'qualification': f_data['qual'],
                    'date_of_joining': f_data['doj'],
                    'specialization': f_data['spec'],
                    'is_hod': f_data['is_hod']
                }
            )
            faculty_records[f_data['username']] = fac_prof
            self.stdout.write(f"  Faculty: {fac_prof.full_name} [{fac_prof.employee_id}]")

        # 3. Seed Course Offerings & Teaching Assignments
        # A. Offering for 22CS52 (Computer Networks, 2022 scheme)
        sem_7 = Semester.objects.get(program=prog_cse, number=7)
        off_cn, _ = CourseOffering.objects.get_or_create(
            course=created_courses_2022[2],  # 22CS52
            academic_year=ay_current,
            semester=sem_7,
            section=sec_2022_a
        )
        FacultyCourseAssignment.objects.get_or_create(
            faculty=faculty_records['faculty_vr'],
            course_offering=off_cn,
            defaults={'role': AssignmentRole.PRIMARY, 'weekly_hours': 4, 'is_approved_by_hod': True}
        )
        self.stdout.write(f"  Teaching Workload: Prof. V. Ramesh &rarr; {off_cn.course.code} (4 hrs/wk)")

        # B. Offering for 25CS101 (Python, 2025 scheme)
        sem_1 = Semester.objects.get(program=prog_cse, number=1)
        off_py, _ = CourseOffering.objects.get_or_create(
            course=created_courses_2025[0],  # 25CS101
            academic_year=ay_current,
            semester=sem_1,
            section=sec_2025_a
        )
        FacultyCourseAssignment.objects.get_or_create(
            faculty=faculty_records['faculty_sowmya'],
            course_offering=off_py,
            defaults={'role': AssignmentRole.PRIMARY, 'weekly_hours': 4, 'is_approved_by_hod': True}
        )
        self.stdout.write(f"  Teaching Workload: Dr. Sowmya Rao &rarr; {off_py.course.code} (4 hrs/wk)")

        # 4. Seed Student Profiles across 12-PO and 11-PO Cohorts
        student_specs = [
            # 12-PO Cohort Students (2022-2026 Batch)
            {
                'username': 'student_demo',
                'usn': '1VA22CS045',
                'first': 'Kavya',
                'last': 'Natarajan',
                'email': 'kavya.n@vtu-college.edu',
                'cohort': cohort_2022,
                'section': sec_2022_a,
                'quota': AdmissionQuota.CET,
                'date': date(2022, 9, 20),
                'offering_to_enroll': off_cn
            },
            {
                'username': 'student_aarav',
                'usn': '1VA22CS001',
                'first': 'Aarav',
                'last': 'Sharma',
                'email': 'aarav.s@vtu-college.edu',
                'cohort': cohort_2022,
                'section': sec_2022_a,
                'quota': AdmissionQuota.COMEDK,
                'date': date(2022, 9, 21),
                'offering_to_enroll': off_cn
            },
            # 11-PO Cohort Students (2025-2029 Batch)
            {
                'username': 'student_aditya',
                'usn': '1VA25CS005',
                'first': 'Aditya',
                'last': 'Iyer',
                'email': 'aditya.i@vtu-college.edu',
                'cohort': cohort_2025,
                'section': sec_2025_a,
                'quota': AdmissionQuota.CET,
                'date': date(2025, 8, 15),
                'offering_to_enroll': off_py
            },
            {
                'username': 'student_meera',
                'usn': '1VA25CS022',
                'first': 'Meera',
                'last': 'Shenoy',
                'email': 'meera.s@vtu-college.edu',
                'cohort': cohort_2025,
                'section': sec_2025_a,
                'quota': AdmissionQuota.SNQ,
                'date': date(2025, 8, 16),
                'offering_to_enroll': off_py
            },
        ]

        for s_data in student_specs:
            u, created = User.objects.get_or_create(
                username=s_data['username'],
                defaults={
                    'first_name': s_data['first'],
                    'last_name': s_data['last'],
                    'email': s_data['email']
                }
            )
            if created or not u.has_usable_password():
                u.set_password('CollegeAdmin@2026')
                u.save()

            u.profile.role = Role.STUDENT
            u.profile.employee_or_usn = s_data['usn']
            u.profile.department = cse_dept
            u.profile.save()

            stud_prof, _ = StudentProfile.objects.get_or_create(
                usn=s_data['usn'],
                defaults={
                    'user': u,
                    'program': prog_cse,
                    'cohort': s_data['cohort'],
                    'current_section': s_data['section'],
                    'admission_quota': s_data['quota'],
                    'admission_date': s_data['date'],
                    'enrollment_status': EnrollmentStatus.ACTIVE
                }
            )

            # Course Enrollment
            StudentCourseEnrollment.objects.get_or_create(
                student=stud_prof,
                course_offering=s_data['offering_to_enroll'],
                defaults={'enrollment_type': EnrollmentType.REGULAR}
            )

            po_info = f"{stud_prof.po_count} POs"
            self.stdout.write(f"  Student: {stud_prof.usn} ({stud_prof.full_name}) &rarr; Scheme: {stud_prof.regulation_scheme.name} [{po_info}]")

        # 5. Audit Log Entry
        AuditEvent.log(
            action='SEED_PHASE3_DATA',
            user=admin_user,
            resource_type='academics_faculty_students',
            details="Seeded curriculum courses, faculty profiles, course offerings, workload assignments, and students across 11-PO/12-PO schemes."
        )

        self.stdout.write(self.style.SUCCESS(
            "\nPhase 3 Curriculum, Faculty, and Students seed completed successfully!"
        ))
