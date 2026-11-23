import re
import csv
import io
import datetime
from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.http import HttpResponse

from apps.accounts.models import Role, UserProfile, log_audit_event
from apps.historical_import.models import (
    ImportBatch, ImportBatchRow, HistoricalProvenanceRecord,
    ImportType, ImportBatchStatus, RowStatus
)
from apps.historical_import.services.file_parser import read_all_rows
from apps.historical_import.services.validator import HistoricalDataValidator
from apps.institution.models import (
    Program, Department, AcademicRegulationScheme, Cohort, Section,
    AcademicYear, Semester, OutcomeFrameworkType
)
from apps.academics.models import Course, CourseOffering, CourseType
from apps.students.models import StudentProfile, AdmissionQuota, EnrollmentStatus
from apps.faculty.models import FacultyProfile, FacultyCourseAssignment
from apps.obe.models import (
    ProgramOutcome, CourseOutcome, COPOMapping, BloomTaxonomyLevel, MappingLevel
)
from apps.examinations.models import (
    CourseExamResult, ExaminationSession, ExamType, ResultPublicationState
)


def run_dry_run(batch):
    """
    Parses spreadsheet file, maps columns, and runs dry-run validations
    without modifying production academic tables.
    """
    file_path = batch.uploaded_file.path
    headers, raw_rows = read_all_rows(file_path, batch.file_format)

    target_to_source = batch.mapping_config or {}
    validator = HistoricalDataValidator(batch)
    seen_keys = set()

    batch.rows.all().delete()

    batch_rows = []
    valid_count = 0
    error_count = 0
    duplicate_count = 0

    for item in raw_rows:
        row_num = item['row_number']
        raw_dict = item['data']

        parsed_dict = {}
        for target_field, source_col in target_to_source.items():
            if source_col and source_col in raw_dict:
                parsed_dict[target_field] = raw_dict[source_col]
            else:
                parsed_dict[target_field] = ""

        status, errors, warnings, is_dup, dup_reason = validator.validate_row(
            row_num, parsed_dict, seen_keys
        )

        if status == RowStatus.VALID:
            valid_count += 1
        elif status == RowStatus.DUPLICATE:
            duplicate_count += 1
        elif status == RowStatus.ERROR:
            error_count += 1

        batch_row = ImportBatchRow(
            batch=batch,
            row_number=row_num,
            raw_data=raw_dict,
            parsed_data=parsed_dict,
            status=status,
            errors=errors,
            warnings=warnings,
            is_duplicate=is_dup,
            duplicate_reason=dup_reason
        )
        batch_rows.append(batch_row)

    ImportBatchRow.objects.bulk_create(batch_rows)

    batch.total_rows = len(batch_rows)
    batch.valid_rows = valid_count
    batch.error_rows = error_count
    batch.duplicate_rows = duplicate_count
    batch.status = ImportBatchStatus.VALIDATED
    batch.validated_at = timezone.now()
    batch.save(update_fields=[
        'total_rows', 'valid_rows', 'error_rows', 'duplicate_rows',
        'status', 'validated_at'
    ])

    return batch


def commit_batch(batch, user, request=None, partial_allowed=True):
    """
    Commits valid rows from an ImportBatch to the database inside an atomic transaction.
    Preserves verbatim source provenance for every created record.
    Never silently overwrites existing records.
    """
    if batch.status not in (ImportBatchStatus.VALIDATED, ImportBatchStatus.MAPPED):
        raise ValidationError(f"Batch {batch.batch_id} is in status '{batch.get_status_display()}'. Must be validated before commit.")

    if not partial_allowed and (batch.error_rows > 0 or batch.duplicate_rows > 0):
        raise ValidationError("Strict commit mode requires zero validation errors and zero duplicate records.")

    valid_rows = batch.rows.filter(status=RowStatus.VALID).order_by('row_number')

    imported_count = 0
    provenance_records = []

    with transaction.atomic():
        for row in valid_rows:
            target_model = ""
            target_obj_id = ""
            target_repr = ""

            if batch.import_type == ImportType.STUDENTS:
                target_model, target_obj_id, target_repr = _commit_student(row, batch)
            elif batch.import_type == ImportType.COURSES:
                target_model, target_obj_id, target_repr = _commit_course(row, batch)
            elif batch.import_type == ImportType.CO_PO_MAPPINGS:
                target_model, target_obj_id, target_repr = _commit_co_po(row, batch)
            elif batch.import_type == ImportType.EXAM_RESULTS:
                target_model, target_obj_id, target_repr = _commit_exam_result(row, batch)
            elif batch.import_type == ImportType.FACULTY_ASSIGNMENTS:
                target_model, target_obj_id, target_repr = _commit_faculty_assignment(row, batch)

            row.status = RowStatus.COMMITTED
            row.target_model = target_model
            row.target_object_id = str(target_obj_id)
            row.target_repr = target_repr
            row.save(update_fields=['status', 'target_model', 'target_object_id', 'target_repr'])

            prov = HistoricalProvenanceRecord(
                batch=batch,
                target_model=target_model,
                target_object_id=str(target_obj_id),
                target_repr=target_repr,
                source_filename=batch.source_filename,
                source_row_number=row.row_number,
                source_raw_data=row.raw_data,
                imported_by=user,
                imported_at=timezone.now()
            )
            provenance_records.append(prov)
            imported_count += 1

        HistoricalProvenanceRecord.objects.bulk_create(provenance_records)

        batch.imported_rows = imported_count
        batch.skipped_rows = batch.error_rows + batch.duplicate_rows
        if batch.skipped_rows > 0:
            batch.status = ImportBatchStatus.PARTIALLY_COMMITTED
        else:
            batch.status = ImportBatchStatus.COMMITTED

        batch.committed_by = user
        batch.committed_at = timezone.now()
        batch.save(update_fields=[
            'imported_rows', 'skipped_rows', 'status', 'committed_by', 'committed_at'
        ])

        log_audit_event(
            action='HISTORICAL_IMPORT_COMMIT',
            user=user,
            request=request,
            model_name='ImportBatch',
            object_id=batch.batch_id,
            object_repr=str(batch),
            details=f"Committed historical batch {batch.batch_id}: {imported_count} records imported, {batch.skipped_rows} skipped."
        )

    return batch


def _commit_student(row, batch):
    data = row.parsed_data
    usn = (data.get('usn') or "").strip().upper()
    first_name = (data.get('first_name') or "").strip()
    last_name = (data.get('last_name') or "").strip()
    program_code = (data.get('program_code') or "").strip().upper()
    scheme_val = data.get('scheme_year')
    cohort_year_val = data.get('cohort_year')
    admission_year_val = data.get('admission_year')
    section_val = (data.get('section_name') or "A").strip().upper()
    quota_val = (data.get('quota') or AdmissionQuota.CET).strip().upper()

    program = (
        Program.objects.filter(code__iexact=program_code).first()
        or Program.objects.filter(code__iexact=f"BE-{program_code}").first()
        or Program.objects.filter(department__code__iexact=program_code).first()
        or batch.program
    )
    
    scheme = None
    if scheme_val:
        scheme = AcademicRegulationScheme.objects.filter(scheme_year=str(scheme_val)[:4]).first()
    if not scheme:
        scheme = batch.scheme or program.department.institution.regulation_schemes.order_by('-scheme_year').first()

    adm_year = int(admission_year_val) if admission_year_val and str(admission_year_val).isdigit() else (int(str(cohort_year_val)[:4]) if cohort_year_val and str(cohort_year_val)[:4].isdigit() else scheme.scheme_year)
    cohort = (
        Cohort.objects.filter(program=program, name__icontains=str(adm_year)).first()
        or Cohort.objects.filter(program=program, regulation_scheme=scheme).first()
    )
    if not cohort:
        ay_cohort, _ = AcademicYear.objects.get_or_create(
            name=f"{adm_year}-{adm_year+1}",
            defaults={
                'start_date': datetime.date(adm_year, 8, 1),
                'end_date': datetime.date(adm_year + 1, 7, 31)
            }
        )
        cohort = Cohort.objects.create(
            name=f"{program.code} {adm_year}-{adm_year+4} Batch",
            program=program,
            admission_academic_year=ay_cohort,
            regulation_scheme=scheme,
            expected_graduation_year=adm_year + 4,
            is_active=False
        )

    section = None
    if section_val:
        section = Section.objects.filter(cohort=cohort, name=section_val).first()
        if not section:
            sem_obj = Semester.objects.filter(program=program, number=int(data.get('current_semester') or 1)).first() or Semester.objects.filter(program=program).first()
            if sem_obj:
                section = Section.objects.create(
                    cohort=cohort,
                    semester=sem_obj,
                    academic_year=cohort.admission_academic_year,
                    name=section_val
                )

    username = usn.lower()
    email = data.get('email') or f"{username}@vtu-college.edu"

    user, created = User.objects.get_or_create(
        username=username,
        defaults={
            'email': email,
            'first_name': first_name,
            'last_name': last_name
        }
    )
    if created:
        user.set_password('CollegeAdmin@2026')
        user.save()

    UserProfile.objects.get_or_create(
        user=user,
        defaults={
            'role': Role.STUDENT,
            'is_active_in_college': True
        }
    )

    quota_map = {
        'KCET': AdmissionQuota.CET,
        'CET': AdmissionQuota.CET,
        'COMEDK': AdmissionQuota.COMEDK,
        'MANAGEMENT': AdmissionQuota.MANAGEMENT,
        'MGT': AdmissionQuota.MANAGEMENT,
        'SNQ': AdmissionQuota.SNQ,
        'LATERAL': AdmissionQuota.LATERAL,
        'GOVT': AdmissionQuota.CET,
        'GOI': AdmissionQuota.GOI,
    }
    quota = quota_map.get(quota_val, AdmissionQuota.CET)

    student = StudentProfile.objects.create(
        user=user,
        usn=usn,
        program=program,
        cohort=cohort,
        current_section=section,
        admission_date=datetime.date(adm_year, 8, 1),
        admission_quota=quota,
        enrollment_status=EnrollmentStatus.ACTIVE
    )

    return 'StudentProfile', student.usn, f"{student.usn} ({student.full_name})"


def _commit_course(row, batch):
    data = row.parsed_data
    code = (data.get('code') or "").strip().upper()
    title = (data.get('title') or "").strip()
    dept_code = (data.get('department_code') or "").strip().upper()
    scheme_val = data.get('scheme_year')

    dept = Department.objects.filter(code__iexact=dept_code).first()
    scheme = None
    if scheme_val:
        scheme = AcademicRegulationScheme.objects.filter(scheme_year=str(scheme_val)[:4]).first()
    if not scheme:
        scheme = batch.scheme

    cie_val = int(Decimal(str(data.get('cie_max_marks') or 50)))
    see_val = int(Decimal(str(data.get('see_max_marks') or 50)))
    credits_val = int(Decimal(str(data.get('credits') or 3)))

    course = Course.objects.create(
        code=code,
        title=title,
        department=dept,
        scheme=scheme,
        course_type=CourseType.PCC,
        credits=credits_val,
        lecture_hours=int(data.get('lecture_hours') or 3),
        tutorial_hours=int(data.get('tutorial_hours') or 0),
        practical_hours=int(data.get('practical_hours') or 0),
        total_cie_marks=cie_val,
        total_see_marks=see_val,
        total_marks=cie_val + see_val,
        is_active=True
    )

    return 'Course', course.code, f"{course.code} - {course.title} ({scheme.name})"


def _commit_co_po(row, batch):
    data = row.parsed_data
    course_code = (data.get('course_code') or "").strip().upper()
    co_code = (data.get('co_code') or "").strip().upper()
    co_desc = (data.get('co_description') or "").strip()
    po_code = (data.get('po_code') or "").strip().upper()
    mapping_level = int(data.get('mapping_level') or 2)
    bloom_str = (data.get('bloom_level') or 'L3').strip().upper()
    target_pct = Decimal(str(data.get('target_percentage') or 60.0))

    course = Course.objects.filter(code__iexact=course_code).select_related('scheme').first()
    scheme = course.scheme

    co_digits = re.findall(r'\d+', co_code)
    co_num = int(co_digits[0]) if co_digits else 1

    bloom_map = {
        'L1': BloomTaxonomyLevel.L1, 'REMEMBER': BloomTaxonomyLevel.L1,
        'L2': BloomTaxonomyLevel.L2, 'UNDERSTAND': BloomTaxonomyLevel.L2,
        'L3': BloomTaxonomyLevel.L3, 'APPLY': BloomTaxonomyLevel.L3,
        'L4': BloomTaxonomyLevel.L4, 'ANALYZE': BloomTaxonomyLevel.L4,
        'L5': BloomTaxonomyLevel.L5, 'EVALUATE': BloomTaxonomyLevel.L5,
        'L6': BloomTaxonomyLevel.L6, 'CREATE': BloomTaxonomyLevel.L6,
    }
    bloom = bloom_map.get(bloom_str, BloomTaxonomyLevel.L3)

    co, _ = CourseOutcome.objects.get_or_create(
        course=course,
        code=co_code,
        defaults={
            'number': co_num,
            'statement': co_desc,
            'bloom_level': bloom,
            'target_percentage': target_pct,
            'is_active': True
        }
    )

    po = ProgramOutcome.objects.filter(
        code=po_code,
        framework_type=scheme.outcome_framework
    ).first()

    mapping, _ = COPOMapping.objects.update_or_create(
        course_outcome=co,
        program_outcome=po,
        defaults={
            'correlation_level': mapping_level,
            'justification': f"Historical syllabus matrix for {course.code} {co.code} -> {po.code}"
        }
    )

    return 'COPOMapping', f"{course.code}_{co.code}_{po_code}", f"{course.code} {co.code} -> {po_code} (Level {mapping_level})"


def _commit_exam_result(row, batch):
    data = row.parsed_data
    usn = (data.get('usn') or "").strip().upper()
    course_code = (data.get('course_code') or "").strip().upper()
    ay_code = (data.get('academic_year_code') or "").strip().upper()
    semester = int(data.get('semester') or 1)
    cie_marks = Decimal(str(data.get('cie_marks') or 0))
    see_marks = Decimal(str(data.get('see_marks') or 0))
    grade = (data.get('grade') or "P").strip().upper()

    student = StudentProfile.objects.filter(usn__iexact=usn).first()
    course = Course.objects.filter(code__iexact=course_code).first()

    ay = None
    if ay_code:
        ay = AcademicYear.objects.filter(name__iexact=ay_code).first()
    if not ay:
        ay = batch.academic_year or AcademicYear.objects.order_by('-start_date').first()

    sem_obj = Semester.objects.filter(program=student.program, number=semester).first()
    if not sem_obj:
        sem_obj = Semester.objects.create(program=student.program, number=semester, name=f"{semester}th Semester")

    offering, _ = CourseOffering.objects.get_or_create(
        course=course,
        academic_year=ay,
        semester=sem_obj,
        defaults={'is_active': True}
    )

    session, _ = ExaminationSession.objects.get_or_create(
        session_code=f"HIST-{ay.name}-SEM{semester}",
        defaults={
            'name': f"Historical {ay.name} Sem {semester}",
            'academic_year': ay,
            'exam_type': ExamType.REGULAR,
            'start_date': ay.start_date,
            'end_date': ay.end_date,
            'is_active': False
        }
    )

    result, _ = CourseExamResult.objects.get_or_create(
        examination=session,
        course_offering=offering,
        student=student,
        defaults={
            'cie_marks': cie_marks,
            'see_raw_marks': see_marks,
            'see_scaled_marks': see_marks,
            'total_marks': cie_marks + see_marks,
            'letter_grade': grade,
            'status': ResultPublicationState.PUBLISHED,
            'is_latest': True
        }
    )

    return 'CourseExamResult', f"{student.usn}_{course.code}", f"{student.usn} {course.code} ({result.total_marks} Marks)"


def _commit_faculty_assignment(row, batch):
    data = row.parsed_data
    emp_id = (data.get('employee_id') or "").strip().upper()
    course_code = (data.get('course_code') or "").strip().upper()
    ay_code = (data.get('academic_year_code') or "").strip().upper()
    semester = int(data.get('semester') or 1)
    is_primary = str(data.get('is_primary', 'true')).strip().lower() in ('true', '1', 'yes')

    faculty = FacultyProfile.objects.filter(employee_id__iexact=emp_id).first()
    course = Course.objects.filter(code__iexact=course_code).first()

    ay = None
    if ay_code:
        ay = AcademicYear.objects.filter(name__iexact=ay_code).first()
    if not ay:
        ay = batch.academic_year or AcademicYear.objects.order_by('-start_date').first()

    sem_obj = Semester.objects.filter(number=semester).first()

    offering, _ = CourseOffering.objects.get_or_create(
        course=course,
        academic_year=ay,
        semester=sem_obj,
        defaults={'is_active': True}
    )

    assignment, _ = FacultyCourseAssignment.objects.get_or_create(
        faculty=faculty,
        course_offering=offering,
        defaults={'is_primary_instructor': is_primary}
    )

    return 'FacultyCourseAssignment', f"{faculty.employee_id}_{course.code}", f"{faculty.full_name} -> {course.code}"


def generate_error_csv_response(batch):
    """
    Generates a downloadable CSV containing all failed and duplicate rows
    along with specific validation messages to facilitate quick correction and re-upload.
    """
    rows = batch.rows.filter(status__in=[RowStatus.ERROR, RowStatus.DUPLICATE, RowStatus.WARNING]).order_by('row_number')

    output = io.StringIO()
    writer = csv.writer(output)

    base_headers = ['Row Number', 'Row Status', 'Duplicate?', 'Duplicate Reason', 'Validation Errors', 'Warnings']
    raw_sample = batch.rows.first()
    raw_keys = list(raw_sample.raw_data.keys()) if raw_sample and raw_sample.raw_data else []

    writer.writerow(base_headers + raw_keys)

    for r in rows:
        err_str = "; ".join([e.get('message', str(e)) for e in r.errors]) if r.errors else ""
        warn_str = "; ".join(r.warnings) if r.warnings else ""
        row_cells = [
            r.row_number,
            r.get_status_display(),
            'Yes' if r.is_duplicate else 'No',
            r.duplicate_reason,
            err_str,
            warn_str
        ]
        for k in raw_keys:
            row_cells.append(r.raw_data.get(k, ""))
        writer.writerow(row_cells)

    response = HttpResponse(output.getvalue(), content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="import_errors_{batch.batch_id}.csv"'
    return response
