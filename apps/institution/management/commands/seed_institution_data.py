"""
Management command to seed verified institutional hierarchy, VTU regulation schemes,
academic years, programs, cohorts, and sections.
"""

from datetime import date
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from apps.institution.models import (
    Institution, Department, DepartmentType, Program, DegreeLevel,
    AcademicYear, AcademicRegulationScheme, OutcomeFrameworkType,
    VerificationStatus, Cohort, Semester, TermType, Section
)
from apps.accounts.models import AuditEvent, UserProfile


class Command(BaseCommand):
    help = 'Seeds realistic institutional hierarchy and versioned VTU regulation schemes (11-PO & 12-PO).'

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("Seeding institutional structure & VTU schemes..."))

        admin_user = User.objects.filter(is_superuser=True).first()

        # 1. Apex Institution
        inst, created = Institution.objects.get_or_create(
            code="1VA",
            defaults={
                'name': "College of Engineering & Technology",
                'university_affiliation': "Visvesvaraya Technological University (VTU), Belagavi",
                'established_year': 1997,
                'address': "VTU Campus Road, Vidyanagar",
                'city': "Bengaluru",
                'state': "Karnataka",
                'pincode': "560064",
                'website': "https://www.vtu-college.edu.in",
                'email': "info@vtu-college.edu.in",
                'phone': "+91-80-28461234"
            }
        )
        self.stdout.write(f"  Institution: {inst.name} [{inst.code}]")

        # 2. Academic Years
        years_data = [
            ("2021-2022", date(2021, 8, 1), date(2022, 7, 31), False),
            ("2022-2023", date(2022, 8, 1), date(2023, 7, 31), False),
            ("2023-2024", date(2023, 8, 1), date(2024, 7, 31), False),
            ("2024-2025", date(2024, 8, 1), date(2025, 7, 31), False),
            ("2025-2026", date(2025, 8, 1), date(2026, 7, 31), True),
            ("2026-2027", date(2026, 8, 1), date(2027, 7, 31), False),
        ]
        academic_years = {}
        for y_name, start, end, is_cur in years_data:
            ay, _ = AcademicYear.objects.get_or_create(
                name=y_name,
                defaults={'start_date': start, 'end_date': end, 'is_current': is_cur}
            )
            academic_years[y_name] = ay
        self.stdout.write(f"  Configured {len(academic_years)} Academic Years (Current: 2025-2026)")

        # 3. VTU Regulation Schemes (11-PO and 12-PO coexistence)
        schemes_data = [
            {
                'name': "VTU 2018 Scheme",
                'scheme_year': 2018,
                'outcome_framework': OutcomeFrameworkType.FRAMEWORK_12_PO,
                'total_credits_required': 175,
                'source_document_title': "VTU CBCS Regulations Governing Bachelor of Engineering 2018-19",
                'source_document_ref_no': "VTU/BGM/Aca-OS/Gen-Cts/2018-19/3321",
                'issuing_authority': "Registrar, Visvesvaraya Technological University",
                'verification_status': VerificationStatus.SUPERSEDED,
                'verification_date': date(2018, 8, 10),
                'verification_remarks': "Verified historical 12-PO scheme, 175 credits required for B.E. award.",
                'is_active_for_admissions': False,
            },
            {
                'name': "VTU 2021 Scheme",
                'scheme_year': 2021,
                'outcome_framework': OutcomeFrameworkType.FRAMEWORK_12_PO,
                'total_credits_required': 160,
                'source_document_title': "VTU Regulations for B.E./B.Tech. Programs with NEP 2020 Multi-Disciplinary Framework",
                'source_document_ref_no': "VTU/BGM/BOS/SO/2021-22/1042",
                'issuing_authority': "Registrar, Visvesvaraya Technological University",
                'verification_status': VerificationStatus.VERIFIED,
                'verification_date': date(2021, 9, 15),
                'verification_remarks': "Verified official NEP-2020 CBCS scheme with 12 Program Outcomes.",
                'is_active_for_admissions': False,
            },
            {
                'name': "VTU 2022 Scheme",
                'scheme_year': 2022,
                'outcome_framework': OutcomeFrameworkType.FRAMEWORK_12_PO,
                'total_credits_required': 160,
                'source_document_title': "VTU Regulations for Under Graduate Programs in Engineering & Technology (B.E./B.Tech.) 2022 Scheme",
                'source_document_ref_no': "VTU/BGM/Aca-OS/Gen-Cts/2022-23/3452",
                'issuing_authority': "Registrar, Visvesvaraya Technological University",
                'verification_status': VerificationStatus.VERIFIED,
                'verification_date': date(2022, 10, 20),
                'verification_remarks': "Verified active scheme for 2022, 2023, and 2024 cohorts; strictly 12 POs.",
                'is_active_for_admissions': True,
            },
            {
                'name': "VTU 2025 Scheme",
                'scheme_year': 2025,
                'outcome_framework': OutcomeFrameworkType.FRAMEWORK_11_PO,
                'total_credits_required': 160,
                'source_document_title': "VTU Regulations Governing 4-Year B.E./B.Tech. Programs (2025 Scheme onwards) with 11 Program Outcomes",
                'source_document_ref_no': "VTU/BGM/Aca/2025-26/Circular-01",
                'issuing_authority': "Academic Senate, Visvesvaraya Technological University",
                'verification_status': VerificationStatus.VERIFIED,
                'verification_date': date(2025, 7, 28),
                'verification_remarks': "Verified 11-PO framework for 2025 scheme onwards; strictly 11 POs without dummy PO12.",
                'is_active_for_admissions': True,
            },
        ]

        schemes = {}
        for s_data in schemes_data:
            s_name = s_data.pop('name')
            sch, created = AcademicRegulationScheme.objects.get_or_create(
                name=s_name,
                defaults={
                    **s_data,
                    'verified_by': admin_user
                }
            )
            schemes[s_name] = sch
            po_text = f"{sch.po_count} POs"
            self.stdout.write(f"  Regulation Scheme: '{sch.name}' [{po_text}] - {sch.get_verification_status_display()}")

        # 4. Departments
        depts_data = [
            ("Computer Science & Engineering", "CSE", DepartmentType.ENGINEERING, 1997),
            ("Information Science & Engineering", "ISE", DepartmentType.ENGINEERING, 2000),
            ("Electronics & Communication Engineering", "ECE", DepartmentType.ENGINEERING, 1997),
            ("Mechanical Engineering", "ME", DepartmentType.ENGINEERING, 1997),
            ("Basic Sciences & Humanities", "BSH", DepartmentType.BASIC_SCIENCES, 1997),
        ]
        departments = {}
        for d_name, d_code, d_type, d_year in depts_data:
            dept, _ = Department.objects.get_or_create(
                code=d_code,
                defaults={
                    'institution': inst,
                    'name': d_name,
                    'department_type': d_type,
                    'established_year': d_year,
                    'is_active': True
                }
            )
            departments[d_code] = dept
        self.stdout.write(f"  Configured {len(departments)} Departments")

        # 5. Programs
        programs_data = [
            ("Bachelor of Engineering in Computer Science & Engineering", "BE-CSE", departments["CSE"]),
            ("Bachelor of Engineering in Information Science & Engineering", "BE-ISE", departments["ISE"]),
            ("Bachelor of Engineering in Electronics & Communication Engineering", "BE-ECE", departments["ECE"]),
            ("Bachelor of Engineering in Mechanical Engineering", "BE-ME", departments["ME"]),
        ]
        programs = {}
        for p_name, p_code, dept in programs_data:
            prog, _ = Program.objects.get_or_create(
                code=p_code,
                defaults={
                    'department': dept,
                    'name': p_name,
                    'degree_level': DegreeLevel.UNDERGRADUATE,
                    'duration_years': 4,
                    'total_semesters': 8,
                    'is_active': True
                }
            )
            programs[p_code] = prog

            # Create standard 8 semesters for each program
            for s_num in range(1, 9):
                Semester.objects.get_or_create(
                    program=prog,
                    number=s_num,
                    defaults={
                        'name': f"Semester {s_num}",
                        'term': TermType.ODD if s_num % 2 != 0 else TermType.EVEN
                    }
                )

        self.stdout.write(f"  Configured {len(programs)} Programs with Semesters 1 to 8")

        # 6. Cohorts (Batches) showing coexistence of 12-PO and 11-PO
        cohorts_spec = [
            # Pre-2025 cohorts -> 12-PO Schemes
            ("BE-CSE 2021-2025 Batch", programs["BE-CSE"], academic_years["2021-2022"], schemes["VTU 2021 Scheme"], 2025),
            ("BE-CSE 2022-2026 Batch", programs["BE-CSE"], academic_years["2022-2023"], schemes["VTU 2022 Scheme"], 2026),
            ("BE-CSE 2023-2027 Batch", programs["BE-CSE"], academic_years["2023-2024"], schemes["VTU 2022 Scheme"], 2027),
            ("BE-CSE 2024-2028 Batch", programs["BE-CSE"], academic_years["2024-2025"], schemes["VTU 2022 Scheme"], 2028),
            # 2025-onward cohort -> 11-PO Scheme
            ("BE-CSE 2025-2029 Batch", programs["BE-CSE"], academic_years["2025-2026"], schemes["VTU 2025 Scheme"], 2029),
        ]

        for c_name, prog, adm_ay, sch, grad_yr in cohorts_spec:
            cohort, created = Cohort.objects.get_or_create(
                program=prog,
                admission_academic_year=adm_ay,
                defaults={
                    'name': c_name,
                    'regulation_scheme': sch,
                    'intake_capacity': 60,
                    'expected_graduation_year': grad_yr,
                    'is_active': True
                }
            )
            status_text = "Created" if created else "Found"
            self.stdout.write(f"  {status_text} Cohort: '{cohort.name}' -> Scheme: '{sch.name}' ({cohort.po_count} POs)")

            # Create Sections 'A' and 'B' for active cohorts in their current semester
            sem_num = 1 if adm_ay.name == "2025-2026" else (7 if adm_ay.name == "2022-2023" else 5)
            sem = Semester.objects.get(program=prog, number=sem_num)
            for sec_name in ['A', 'B']:
                Section.objects.get_or_create(
                    cohort=cohort,
                    semester=sem,
                    academic_year=academic_years["2025-2026"],
                    name=sec_name,
                    defaults={'max_capacity': 60, 'room_number': f"LH-{sem_num}0{1 if sec_name == 'A' else 2}"}
                )

        # 7. Link synthetic profiles from Phase 1 to their real Department
        cse_dept = departments["CSE"]
        for username in ['faculty_vr', 'hod_cse', 'student_demo']:
            try:
                user = User.objects.get(username=username)
                if hasattr(user, 'profile'):
                    user.profile.department = cse_dept
                    user.profile.department_name = cse_dept.name
                    user.profile.save()
            except User.DoesNotExist:
                pass

        # 8. Audit event logging
        AuditEvent.log(
            action='SEED_INSTITUTION_DATA',
            user=admin_user,
            resource_type='institution.all',
            details="Seeded VTU college hierarchy, departments, programs, 11-PO/12-PO schemes, cohorts, and sections."
        )

        self.stdout.write(self.style.SUCCESS(
            "\nInstitutional hierarchy and versioned VTU scheme seed completed successfully!"
        ))
