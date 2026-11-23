import os
import io
import datetime
import openpyxl
from decimal import Decimal
from django.test import TestCase, RequestFactory
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core.exceptions import ValidationError
from django.urls import reverse

from apps.accounts.models import Role, UserProfile, AuditEvent
from apps.institution.models import (
    Institution, Program, Department, AcademicRegulationScheme, Cohort, AcademicYear, OutcomeFrameworkType
)
from apps.academics.models import Course, CourseType
from apps.students.models import StudentProfile, AdmissionQuota, EnrollmentStatus
from apps.obe.models import ProgramOutcome, CourseOutcome, COPOMapping, BloomTaxonomyLevel
from apps.examinations.models import CourseExamResult, ExaminationSession, ResultStatus
from apps.historical_import.models import (
    ImportBatch, ImportBatchRow, HistoricalProvenanceRecord,
    ManualHistoricalRecord, ImportType, ImportBatchStatus, RowStatus
)
from apps.historical_import.services.file_parser import (
    parse_file_headers_and_preview, read_all_rows
)
from apps.historical_import.services.column_mapper import (
    auto_map_columns, validate_column_mapping
)
from apps.historical_import.services.importer import (
    run_dry_run, commit_batch, generate_error_csv_response
)


class HistoricalImportTestCase(TestCase):
    def setUp(self):
        # 1. Users
        self.admin = User.objects.create_user(username='admin_user', password='password123')
        self.admin.profile.role = Role.SUPER_ADMIN
        self.admin.profile.is_active_in_college = True
        self.admin.profile.save()

        self.student_user = User.objects.create_user(username='student_user', password='password123')
        self.student_user.profile.role = Role.STUDENT
        self.student_user.profile.is_active_in_college = True
        self.student_user.profile.save()

        # 2. Institutional Foundation
        self.inst = Institution.objects.create(name='College of Engineering', code='1VA')
        self.dept = Department.objects.create(institution=self.inst, name='Computer Science & Engineering', code='CSE')
        self.prog = Program.objects.create(name='B.E. Computer Science', code='CSE', department=self.dept)

        # 3. Both 12-PO and 11-PO Schemes for Coexistence Testing
        self.scheme_12po = AcademicRegulationScheme.objects.create(
            name='VTU 2018 Scheme (12-PO)',
            scheme_year=2018,
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_12_PO,
            total_credits_required=175
        )
        self.scheme_11po = AcademicRegulationScheme.objects.create(
            name='VTU 2025 Scheme (11-PO)',
            scheme_year=2025,
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_11_PO,
            total_credits_required=160
        )

        # 4. Program Outcomes for 12-PO and 11-PO
        for i in range(1, 13):
            ProgramOutcome.objects.create(
                code=f"PO{i}",
                number=i,
                title=f"Program Outcome {i}",
                description=f"Official graduate attribute PO{i}",
                framework_type=OutcomeFrameworkType.FRAMEWORK_12_PO
            )

        for i in range(1, 12):
            ProgramOutcome.objects.create(
                code=f"PO{i}",
                number=i,
                title=f"Program Outcome {i}",
                description=f"Official graduate attribute PO{i}",
                framework_type=OutcomeFrameworkType.FRAMEWORK_11_PO
            )

        # 5. Academic Year
        self.ay = AcademicYear.objects.create(name='2021-2022', start_date='2021-08-01', end_date='2022-07-31')

        # 6. Cohort
        self.cohort = Cohort.objects.create(
            name='CSE 2018-2022',
            program=self.prog,
            admission_academic_year=self.ay,
            regulation_scheme=self.scheme_12po,
            expected_graduation_year=2022
        )

        # 7. Pre-existing course
        self.course_12po = Course.objects.create(
            code='18CS51',
            title='Management and Entrepreneurship',
            department=self.dept,
            scheme=self.scheme_12po,
            credits=3,
            total_cie_marks=40,
            total_see_marks=60,
            total_marks=100,
            is_active=True
        )

    def test_file_parser_csv(self):
        """Test parsing CSV headers and previewing rows."""
        csv_data = "USN,Name,Branch\n1VA18CS001,Arun,CSE\n1VA18CS002,Bindu,CSE\n"
        f = ContentFile(csv_data.encode('utf-8'))
        info = parse_file_headers_and_preview(f, 'csv')
        self.assertEqual(info['headers'], ['USN', 'Name', 'Branch'])
        self.assertEqual(len(info['preview_rows']), 2)
        self.assertEqual(info['preview_rows'][0]['data']['USN'], '1VA18CS001')

    def test_file_parser_xlsx(self):
        """Test parsing Excel XLSX headers and rows."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["CourseCode", "CourseTitle", "Credits"])
        ws.append(["18CS52", "Computer Networks", 4.0])
        stream = io.BytesIO()
        wb.save(stream)
        xlsx_bytes = stream.getvalue()

        f = ContentFile(xlsx_bytes)
        info = parse_file_headers_and_preview(f, 'xlsx')
        self.assertEqual(info['headers'], ['CourseCode', 'CourseTitle', 'Credits'])
        self.assertEqual(len(info['preview_rows']), 1)
        self.assertEqual(info['preview_rows'][0]['data']['CourseCode'], '18CS52')

    def test_column_mapper_auto_and_validation(self):
        """Test fuzzy auto-mapping and validation of required fields."""
        headers = ['univ_seat_no', 'student_name', 'branch', 'quota']
        mapping = auto_map_columns(ImportType.STUDENTS, headers)
        self.assertEqual(mapping['usn'], 'univ_seat_no')
        self.assertEqual(mapping['first_name'], 'student_name')
        self.assertEqual(mapping['program_code'], 'branch')

        is_valid, missing = validate_column_mapping(ImportType.STUDENTS, mapping)
        self.assertTrue(is_valid)
        self.assertEqual(missing, [])

        # Missing required field
        incomplete_mapping = {'usn': 'univ_seat_no'}
        is_valid_inc, missing_inc = validate_column_mapping(ImportType.STUDENTS, incomplete_mapping)
        self.assertFalse(is_valid_inc)
        self.assertIn('First Name / Student Name', missing_inc)

    def test_student_import_dry_run_and_partial_commit(self):
        """
        Tests student import with:
        - Valid rows
        - Intra-file duplicate USN
        - Database pre-existing duplicate USN (never silently overwritten)
        - Invalid program code error
        - Safe partial commit isolating errors and recording provenance
        """
        # Pre-seed one student in DB to test database duplicate detection
        existing_user = User.objects.create_user('1va18cs001', 'e@vtu.edu', 'pass')
        StudentProfile.objects.create(
            user=existing_user,
            usn='1VA18CS001',
            program=self.prog,
            cohort=self.cohort,
            admission_date=datetime.date(2018, 8, 1)
        )

        csv_content = (
            "USN,First_Name,Last_Name,Branch,Admission_Year\n"
            "1VA18CS001,Existing,Student,CSE,2018\n"  # Database Duplicate!
            "1VA18CS002,Sunil,Kumar,CSE,2018\n"     # Valid Row
            "1VA18CS003,Rekha,Devi,CSE,2018\n"      # Valid Row
            "1VA18CS002,Sunil,Kumar,CSE,2018\n"     # Intra-File Duplicate!
            "1VA18CS004,Bad,Branch,INVALID_DEPT,2018\n" # Invalid Branch Error!
        )

        batch = ImportBatch.objects.create(
            title='Student Test Batch',
            import_type=ImportType.STUDENTS,
            source_filename='test_students.csv',
            file_format='csv',
            scheme=self.scheme_12po,
            program=self.prog,
            created_by=self.admin
        )
        batch.uploaded_file.save('test_students.csv', ContentFile(csv_content.encode('utf-8')))

        headers = ['USN', 'First_Name', 'Last_Name', 'Branch', 'Admission_Year']
        batch.mapping_config = auto_map_columns(ImportType.STUDENTS, headers)
        batch.save()

        # 1. Execute Dry Run
        run_dry_run(batch)
        self.assertEqual(batch.total_rows, 5)
        self.assertEqual(batch.valid_rows, 2)       # 1VA18CS002 (first occurrence) and 1VA18CS003
        self.assertEqual(batch.duplicate_rows, 2)   # 1VA18CS001 (db dup) and second 1VA18CS002 (file dup)
        self.assertEqual(batch.error_rows, 1)       # 1VA18CS004 (invalid program)
        self.assertEqual(batch.status, ImportBatchStatus.VALIDATED)

        # Verify duplicate rows have duplicate reasons
        dup_rows = batch.rows.filter(status=RowStatus.DUPLICATE)
        self.assertEqual(dup_rows.count(), 2)
        self.assertTrue(any("already exists in institutional database" in r.duplicate_reason for r in dup_rows))
        self.assertTrue(any("appears multiple times in uploaded file" in r.duplicate_reason for r in dup_rows))

        # 2. Execute Safe Partial Commit
        commit_batch(batch, user=self.admin, partial_allowed=True)
        self.assertEqual(batch.status, ImportBatchStatus.PARTIALLY_COMMITTED)
        self.assertEqual(batch.imported_rows, 2)
        self.assertEqual(batch.skipped_rows, 3)

        # Verify new students created
        self.assertTrue(StudentProfile.objects.filter(usn='1VA18CS002').exists())
        self.assertTrue(StudentProfile.objects.filter(usn='1VA18CS003').exists())

        # Verify pre-existing student was NOT overwritten
        s1 = StudentProfile.objects.get(usn='1VA18CS001')
        self.assertEqual(s1.user.username, '1va18cs001')

        # Verify Provenance Records were created
        provs = HistoricalProvenanceRecord.objects.filter(batch=batch)
        self.assertEqual(provs.count(), 2)
        self.assertEqual(provs.first().source_filename, 'test_students.csv')
        self.assertEqual(provs.first().target_model, 'StudentProfile')

    def test_strict_commit_mode_rolls_back_on_errors(self):
        """When partial_allowed=False and errors exist, commit is aborted without changes."""
        csv_content = (
            "USN,First_Name,Branch\n"
            "1VA18CS050,Anil,CSE\n"
            "1VA18CS051,Bad,NONEXISTENT_DEPT\n"
        )
        batch = ImportBatch.objects.create(
            title='Strict Commit Test',
            import_type=ImportType.STUDENTS,
            source_filename='strict_test.csv',
            file_format='csv',
            scheme=self.scheme_12po,
            program=self.prog,
            created_by=self.admin
        )
        batch.uploaded_file.save('strict_test.csv', ContentFile(csv_content.encode('utf-8')))
        batch.mapping_config = auto_map_columns(ImportType.STUDENTS, ['USN', 'First_Name', 'Branch'])
        batch.save()

        run_dry_run(batch)
        self.assertEqual(batch.valid_rows, 1)
        self.assertEqual(batch.error_rows, 1)

        with self.assertRaises(ValidationError):
            commit_batch(batch, user=self.admin, partial_allowed=False)

        # Confirm rollback: valid student was NOT committed
        self.assertFalse(StudentProfile.objects.filter(usn='1VA18CS050').exists())

    def test_course_import_xlsx(self):
        """Test historical course catalog import from Excel XLSX."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["Code", "Title", "Dept", "Semester", "Credits", "CIE_Max", "SEE_Max"])
        ws.append(["18CS53", "Database Management Systems", "CSE", 5, 4.0, 40, 60])
        ws.append(["18CS54", "Automata Theory and Computability", "CSE", 5, 3.0, 40, 60])
        stream = io.BytesIO()
        wb.save(stream)
        xlsx_bytes = stream.getvalue()

        batch = ImportBatch.objects.create(
            title='Course Excel Batch',
            import_type=ImportType.COURSES,
            source_filename='courses.xlsx',
            file_format='xlsx',
            scheme=self.scheme_12po,
            created_by=self.admin
        )
        batch.uploaded_file.save('courses.xlsx', ContentFile(xlsx_bytes))
        batch.mapping_config = auto_map_columns(
            ImportType.COURSES,
            ["Code", "Title", "Dept", "Semester", "Credits", "CIE_Max", "SEE_Max"]
        )
        batch.save()

        run_dry_run(batch)
        self.assertEqual(batch.valid_rows, 2)
        self.assertEqual(batch.error_rows, 0)

        commit_batch(batch, user=self.admin, partial_allowed=True)
        self.assertEqual(batch.status, ImportBatchStatus.COMMITTED)
        self.assertTrue(Course.objects.filter(code='18CS53').exists())
        self.assertTrue(Course.objects.filter(code='18CS54').exists())

    def test_co_po_matrix_12po_framework_preservation(self):
        """
        Crucial requirement: Pre-2025 schemes use the 12-PO framework.
        PO12 must be completely valid and preserved.
        """
        copo_csv = (
            "Course_Code,CO_Code,Statement,Bloom_Level,Target_Percent,PO_Code,Correlation_Level\n"
            "18CS51,CO1,Understand management principles,UNDERSTAND,60.0,PO1,3\n"
            "18CS51,CO2,Engage in lifelong professional learning,APPLY,65.0,PO12,3\n"  # Valid PO12 in 12-PO!
        )
        batch = ImportBatch.objects.create(
            title='12-PO Matrix Import',
            import_type=ImportType.CO_PO_MAPPINGS,
            source_filename='12po_matrix.csv',
            file_format='csv',
            scheme=self.scheme_12po,
            created_by=self.admin
        )
        batch.uploaded_file.save('12po_matrix.csv', ContentFile(copo_csv.encode('utf-8')))
        batch.mapping_config = auto_map_columns(
            ImportType.CO_PO_MAPPINGS,
            ["Course_Code", "CO_Code", "Statement", "Bloom_Level", "Target_Percent", "PO_Code", "Correlation_Level"]
        )
        batch.save()

        run_dry_run(batch)
        self.assertEqual(batch.valid_rows, 2)
        self.assertEqual(batch.error_rows, 0)

        commit_batch(batch, user=self.admin)
        self.assertEqual(batch.status, ImportBatchStatus.COMMITTED)

        # Check CO and PO12 mapping in DB
        co2 = CourseOutcome.objects.get(course=self.course_12po, code='CO2')
        po12 = ProgramOutcome.objects.get(code='PO12', framework_type=OutcomeFrameworkType.FRAMEWORK_12_PO)
        mapping = COPOMapping.objects.get(course_outcome=co2, program_outcome=po12)
        self.assertEqual(mapping.correlation_level, 3)

    def test_co_po_matrix_11po_scheme_rejects_po12(self):
        """
        Crucial requirement: 2025+ schemes use the 11-PO framework.
        Attempting to map PO12 on an 11-PO scheme must be rejected with a row validation error!
        """
        course_11po = Course.objects.create(
            code='25CS101',
            title='Problem Solving with Python',
            department=self.dept,
            scheme=self.scheme_11po,
            credits=4,
            total_cie_marks=50,
            total_see_marks=50,
            total_marks=100,
            is_active=True
        )

        copo_csv = (
            "Course_Code,CO_Code,Statement,Bloom_Level,Target_Percent,PO_Code,Correlation_Level\n"
            "25CS101,CO1,Understand syntax and semantics,UNDERSTAND,60.0,PO1,3\n"
            "25CS101,CO2,Attempting invalid PO12 on 11-PO scheme,APPLY,60.0,PO12,2\n"  # Violation!
        )
        batch = ImportBatch.objects.create(
            title='11-PO Violation Test Batch',
            import_type=ImportType.CO_PO_MAPPINGS,
            source_filename='11po_violation.csv',
            file_format='csv',
            scheme=self.scheme_11po,
            created_by=self.admin
        )
        batch.uploaded_file.save('11po_violation.csv', ContentFile(copo_csv.encode('utf-8')))
        batch.mapping_config = auto_map_columns(
            ImportType.CO_PO_MAPPINGS,
            ["Course_Code", "CO_Code", "Statement", "Bloom_Level", "Target_Percent", "PO_Code", "Correlation_Level"]
        )
        batch.save()

        run_dry_run(batch)
        self.assertEqual(batch.valid_rows, 1)
        self.assertEqual(batch.error_rows, 1)

        err_row = batch.rows.get(row_number=3)
        self.assertEqual(err_row.status, RowStatus.ERROR)
        self.assertTrue(any("PO12 is not valid for 2025+ scheme" in e['message'] for e in err_row.errors))

    def test_download_error_csv(self):
        """Test downloading CSV error report for batches with validation errors."""
        csv_content = "USN,First_Name,Branch\n1VA18CS099,Bad,UNKNOWN_BRANCH\n"
        batch = ImportBatch.objects.create(
            title='Error CSV Test',
            import_type=ImportType.STUDENTS,
            source_filename='bad_file.csv',
            file_format='csv',
            scheme=self.scheme_12po,
            program=self.prog,
            created_by=self.admin
        )
        batch.uploaded_file.save('bad_file.csv', ContentFile(csv_content.encode('utf-8')))
        batch.mapping_config = auto_map_columns(ImportType.STUDENTS, ['USN', 'First_Name', 'Branch'])
        batch.save()
        run_dry_run(batch)

        response = generate_error_csv_response(batch)
        self.assertEqual(response.status_code, 200)
        self.assertIn('text/csv', response['Content-Type'])
        self.assertIn('UNKNOWN_BRANCH', response.content.decode('utf-8'))

    def test_manual_historical_record_creation(self):
        """Test authorized manual entry of exceptional historical records."""
        rec = ManualHistoricalRecord.objects.create(
            record_type=ImportType.STUDENTS,
            entity_identifier='1VA18CS088',
            title='Lateral Entry Exemption',
            scheme=self.scheme_12po,
            academic_year=self.ay,
            payload={'usn': '1VA18CS088', 'quota': 'LATERAL'},
            justification='DTE Transfer Order #1234 authorized special transfer.',
            entered_by=self.admin
        )
        self.assertEqual(str(rec), "Manual Historical Students & Admissions - 1VA18CS088 (Pending Verification)")
        self.assertEqual(rec.payload['quota'], 'LATERAL')

    def test_server_side_role_protection(self):
        """Unauthorized roles (e.g. Student) are blocked from uploading or committing batches."""
        self.client.login(username='student_user', password='password123')
        upload_url = reverse('historical_import:batch_upload')
        response = self.client.get(upload_url)
        # Should be forbidden (403)
        self.assertEqual(response.status_code, 403)
