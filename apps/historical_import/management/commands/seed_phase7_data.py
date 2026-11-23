import os
import io
import csv
import openpyxl
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.core.files.base import ContentFile
from django.contrib.auth.models import User
from django.utils import timezone

from apps.accounts.models import Role, UserProfile
from apps.institution.models import (
    Program, Department, AcademicRegulationScheme, Cohort, AcademicYear, OutcomeFrameworkType
)
from apps.academics.models import Course, CourseType
from apps.students.models import StudentProfile, AdmissionQuota
from apps.historical_import.models import (
    ImportBatch, ImportType, ImportBatchStatus, RowStatus,
    ManualHistoricalRecord
)
from apps.historical_import.services.column_mapper import auto_map_columns
from apps.historical_import.services.importer import run_dry_run, commit_batch


class Command(BaseCommand):
    help = 'Seeds Phase 7 historical migration batches, CSV/XLSX sample files, and provenance records'

    def handle(self, *args, **options):
        self.stdout.write("--- Seeding Phase 7: Historical Data Migration & Provenance ---")

        admin_user = User.objects.filter(username='admin').first()
        if not admin_user:
            admin_user = User.objects.filter(is_superuser=True).first()

        cse_dept = Department.objects.filter(code='CSE').first()
        cse_prog = Program.objects.filter(code='CSE').first()
        scheme_2018 = AcademicRegulationScheme.objects.filter(scheme_year=2018).first()
        scheme_2021 = AcademicRegulationScheme.objects.filter(scheme_year=2021).first()
        scheme_2025 = AcademicRegulationScheme.objects.filter(scheme_year=2025).first()
        ay_2021 = AcademicYear.objects.filter(name='2021-2022').first() or AcademicYear.objects.first()

        if not scheme_2018:
            # Fallback create 2018 scheme if not seeded
            scheme_2018 = AcademicRegulationScheme.objects.create(
                name='VTU 2018 Scheme (12-PO Framework)',
                scheme_year=2018,
                outcome_framework=OutcomeFrameworkType.FRAMEWORK_12_PO,
                total_credits_required=175,
                cie_weight_percent=40,
                see_weight_percent=60
            )

        # -------------------------------------------------------------
        # 1. Batch 1: Historical Students (2018 Scheme, CSV, Committed)
        # -------------------------------------------------------------
        student_csv_content = (
            "Univ_Seat_No,Candidate_Name,Surname,Branch,Scheme_Year,Admission_Batch,Quota,Category,Email,Contact_Number,Semester\n"
            "1VA18CS010,Kavita,Rao,CSE,2018,2018,KCET,GM,kavita.rao@vtu.edu,9876543201,8\n"
            "1VA18CS011,Nikhil,Sharma,CSE,2018,2018,COMEDK,2A,nikhil.s@vtu.edu,9876543202,8\n"
            "1VA18CS012,Pooja,Patil,CSE,2018,2018,MANAGEMENT,GM,pooja.p@vtu.edu,9876543203,8\n"
            "1VA18CS013,Rahul,Deshmukh,CSE,2018,2018,GOVT,SC,rahul.d@vtu.edu,9876543204,8\n"
            "1VA18CS010,Kavita,Rao,CSE,2018,2018,KCET,GM,duplicate@vtu.edu,9876543205,8\n"  # Intra-batch duplicate!
            "1VA18CS099,Invalid,Student,XYZ_UNKNOWN,2018,2018,KCET,GM,bad@vtu.edu,9876543206,8\n"  # Invalid branch error!
        )

        batch_students = ImportBatch.objects.filter(title='2018 Scheme CSE Historical Students Batch').first()
        if not batch_students:
            batch_students = ImportBatch.objects.create(
                title='2018 Scheme CSE Historical Students Batch',
                import_type=ImportType.STUDENTS,
                source_filename='historical_cse_students_2018.csv',
                file_format='csv',
                scheme=scheme_2018,
                program=cse_prog,
                notes='Legacy admissions archive from VTU 2018 Scheme admission cycle.',
                created_by=admin_user,
                status=ImportBatchStatus.PENDING
            )
            batch_students.uploaded_file.save('historical_cse_students_2018.csv', ContentFile(student_csv_content.encode('utf-8')))

        # Configure mapping
        file_headers = ["Univ_Seat_No", "Candidate_Name", "Surname", "Branch", "Scheme_Year", "Admission_Batch", "Quota", "Category", "Email", "Contact_Number", "Semester"]
        mapping_students = auto_map_columns(ImportType.STUDENTS, file_headers)
        batch_students.mapping_config = mapping_students
        batch_students.save()

        # Run dry run
        run_dry_run(batch_students)
        # Commit valid rows (skipping duplicate 1VA18CS010 and invalid branch)
        commit_batch(batch_students, user=admin_user, partial_allowed=True)

        self.stdout.write(f"  [x] Batch 1 (Students): {batch_students.imported_rows} records committed, {batch_students.skipped_rows} skipped (duplicate & invalid isolated).")

        # -------------------------------------------------------------
        # 2. Batch 2: Historical Courses (2018 Scheme, XLSX, Committed)
        # -------------------------------------------------------------
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Courses"
        ws.append(["Course_Code", "Subject_Name", "Dept", "Scheme", "Sem", "Type", "Credits", "L", "T", "P", "CIE_Max", "SEE_Max"])
        ws.append(["18CS71", "Artificial Intelligence and Machine Learning", "CSE", "2018", 7, "INTEGRATED", 4.0, 3, 0, 2, 40, 60])
        ws.append(["18CS72", "Big Data and Analytics", "CSE", "2018", 7, "THEORY", 4.0, 4, 0, 0, 40, 60])
        ws.append(["18CS73", "User Interface Design", "CSE", "2018", 7, "THEORY", 3.0, 3, 0, 0, 40, 60])

        stream = io.BytesIO()
        wb.save(stream)
        xlsx_io = stream.getvalue()

        batch_courses = ImportBatch.objects.filter(title='2018 Scheme 7th Semester Courses (Excel)').first()
        if not batch_courses:
            batch_courses = ImportBatch.objects.create(
                title='2018 Scheme 7th Semester Courses (Excel)',
                import_type=ImportType.COURSES,
                source_filename='vtu_2018_sem7_courses.xlsx',
                file_format='xlsx',
                scheme=scheme_2018,
                notes='Curriculum archive imported from college syllabus spreadsheet.',
                created_by=admin_user,
                status=ImportBatchStatus.PENDING
            )
            batch_courses.uploaded_file.save('vtu_2018_sem7_courses.xlsx', ContentFile(xlsx_io))

        course_headers = ["Course_Code", "Subject_Name", "Dept", "Scheme", "Sem", "Type", "Credits", "L", "T", "P", "CIE_Max", "SEE_Max"]
        batch_courses.mapping_config = auto_map_columns(ImportType.COURSES, course_headers)
        batch_courses.save()

        run_dry_run(batch_courses)
        commit_batch(batch_courses, user=admin_user, partial_allowed=True)
        self.stdout.write(f"  [x] Batch 2 (Courses XLSX): {batch_courses.imported_rows} courses imported cleanly.")

        # -------------------------------------------------------------
        # 3. Batch 3: Historical 12-PO Matrix (2018 Scheme, Preserves 12-PO!)
        # -------------------------------------------------------------
        copo_csv_content = (
            "Course_Code,CO_Code,Statement,Bloom_Level,Target_Percent,PO_Code,Correlation_Level\n"
            "18CS71,CO1,Understand fundamentals of machine learning algorithms,UNDERSTAND,60.0,PO1,3\n"
            "18CS71,CO2,Apply supervised learning techniques on engineering datasets,APPLY,65.0,PO2,3\n"
            "18CS71,CO3,Evaluate neural network topologies and deep architectures,EVALUATE,60.0,PO3,2\n"
            "18CS71,CO4,Address professional and societal impacts of automated systems,APPLY,55.0,PO8,2\n"
            "18CS71,CO5,Engage in continuous lifelong learning in modern AI technologies,UNDERSTAND,70.0,PO12,3\n"  # Real 12-PO usage preserved!
        )

        batch_copo = ImportBatch.objects.filter(title='2018 Scheme 18CS71 Articulation Matrix (12-PO)').first()
        if not batch_copo:
            batch_copo = ImportBatch.objects.create(
                title='2018 Scheme 18CS71 Articulation Matrix (12-PO)',
                import_type=ImportType.CO_PO_MAPPINGS,
                source_filename='18CS71_co_po_matrix_12po.csv',
                file_format='csv',
                scheme=scheme_2018,
                notes='Historical CO definitions and 12-PO mappings. PO12 lifelong learning mapping fully preserved.',
                created_by=admin_user,
                status=ImportBatchStatus.PENDING
            )
            batch_copo.uploaded_file.save('18CS71_co_po_matrix_12po.csv', ContentFile(copo_csv_content.encode('utf-8')))

        copo_headers = ["Course_Code", "CO_Code", "Statement", "Bloom_Level", "Target_Percent", "PO_Code", "Correlation_Level"]
        batch_copo.mapping_config = auto_map_columns(ImportType.CO_PO_MAPPINGS, copo_headers)
        batch_copo.save()

        run_dry_run(batch_copo)
        commit_batch(batch_copo, user=admin_user, partial_allowed=True)
        self.stdout.write(f"  [x] Batch 3 (12-PO Matrix): {batch_copo.imported_rows} CO-PO correlations committed (12-PO framework preserved).")

        # -------------------------------------------------------------
        # 4. Batch 4: 2025 Scheme Dry-Run Demo (Rejects PO12 on 11-PO)
        # -------------------------------------------------------------
        if scheme_2025:
            # Create a 2025 course if needed
            c25 = Course.objects.filter(code='25CS101').first()
            if not c25:
                c25 = Course.objects.create(
                    code='25CS101',
                    title='Introduction to Computing and Problem Solving',
                    department=cse_dept,
                    regulation_scheme=scheme_2025,
                    semester=1,
                    credits=Decimal('4.0'),
                    cie_max_marks=Decimal('50'),
                    see_max_marks=Decimal('50'),
                    is_active=True
                )

            copo_2025_csv = (
                "Course_Code,CO_Code,Statement,Bloom_Level,Target_Percent,PO_Code,Correlation_Level\n"
                "25CS101,CO1,Understand core programming constructs,UNDERSTAND,60.0,PO1,3\n"
                "25CS101,CO2,Apply modular programming concepts,APPLY,65.0,PO2,2\n"
                "25CS101,CO3,Demonstrate project management and lifelong learning,APPLY,60.0,PO11,3\n"
                "25CS101,CO4,Invalid PO12 attempt under 11-PO scheme,APPLY,60.0,PO12,2\n"  # Intentionally invalid on 11-PO!
            )

            batch_2025 = ImportBatch.objects.filter(title='2025 Scheme 11-PO Validation Demo Batch').first()
            if not batch_2025:
                batch_2025 = ImportBatch.objects.create(
                    title='2025 Scheme 11-PO Validation Demo Batch',
                    import_type=ImportType.CO_PO_MAPPINGS,
                    source_filename='25CS101_co_po_11po_validation.csv',
                    file_format='csv',
                    scheme=scheme_2025,
                    notes='Demonstrates 11-PO framework enforcement: PO1-PO11 valid, PO12 rejected as validation error.',
                    created_by=admin_user,
                    status=ImportBatchStatus.PENDING
                )
                batch_2025.uploaded_file.save('25CS101_co_po_11po_validation.csv', ContentFile(copo_2025_csv.encode('utf-8')))

            batch_2025.mapping_config = auto_map_columns(ImportType.CO_PO_MAPPINGS, copo_headers)
            batch_2025.save()
            run_dry_run(batch_2025)
            self.stdout.write(f"  [x] Batch 4 (11-PO Scheme Validation): Validated. {batch_2025.valid_rows} valid rows, {batch_2025.error_rows} error rows (PO12 correctly rejected on 11-PO framework).")

        # -------------------------------------------------------------
        # 5. Manual Exceptional Record Demo
        # -------------------------------------------------------------
        manual_rec = ManualHistoricalRecord.objects.filter(entity_identifier='1VA18CS088').first()
        if not manual_rec:
            manual_rec = ManualHistoricalRecord.objects.create(
                record_type=ImportType.STUDENTS,
                entity_identifier='1VA18CS088',
                title='Lateral Entry Special Admission Transfer',
                scheme=scheme_2018,
                academic_year=ay_2021,
                payload={
                    'usn': '1VA18CS088',
                    'name': 'Girish Hegde',
                    'transfer_from': 'Govt Polytechnic Karwar',
                    'admission_order': 'DTE/ADM/2019/LE-049',
                    'direct_semester': 3
                },
                justification='Direct 3rd semester diploma lateral entry authorized via DTE official government transfer order.',
                entered_by=admin_user,
                is_verified=True,
                verified_by=admin_user,
                verified_at=timezone.now()
            )
            self.stdout.write(f"  [x] Manual Exceptional Record: {manual_rec.entity_identifier} logged with institutional justification.")

        self.stdout.write(self.style.SUCCESS("--- Phase 7 Seeding Completed Successfully ---"))
