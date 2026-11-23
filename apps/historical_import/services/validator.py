import re
from decimal import Decimal
from django.core.exceptions import ObjectDoesNotExist
from apps.historical_import.models import ImportType, RowStatus
from apps.institution.models import (
    Program, Department, AcademicRegulationScheme, Cohort, Section,
    AcademicYear, OutcomeFrameworkType
)
from apps.academics.models import Course, CourseType
from apps.students.models import StudentProfile, AdmissionQuota
from apps.faculty.models import FacultyProfile, FacultyCourseAssignment
from apps.obe.models import (
    ProgramOutcome, CourseOutcome, COPOMapping, BloomTaxonomyLevel, MappingLevel
)
from apps.examinations.models import CourseExamResult, ResultStatus, ExaminationSession


class HistoricalDataValidator:
    """
    Validates parsed historical spreadsheet rows with strict domain integrity,
    scheme & 11-PO/12-PO framework preservation, intra-batch duplicate detection,
    and database conflict prevention.
    """

    def __init__(self, batch):
        self.batch = batch
        self.import_type = batch.import_type
        self.default_scheme = batch.scheme
        self.default_program = batch.program
        self.default_academic_year = batch.academic_year

        # In-memory caches for fast lookups
        self._programs = {}
        for p in Program.objects.select_related('department').all():
            self._programs[p.code.upper()] = p
            clean_branch = p.code.upper().replace('BE-', '').replace('B.E.-', '').replace('BTECH-', '')
            self._programs[clean_branch] = p
            if p.department:
                self._programs[p.department.code.upper()] = p

        self._departments = {d.code.upper(): d for d in Department.objects.all()}
        self._schemes_by_year = {s.scheme_year: s for s in AcademicRegulationScheme.objects.all()}
        self._schemes_by_name = {s.name.upper(): s for s in AcademicRegulationScheme.objects.all()}
        self._academic_years = {ay.name.upper(): ay for ay in AcademicYear.objects.all()}

    def validate_row(self, row_number, parsed_data, seen_keys):
        """
        Validates one row.
        Returns:
            status (RowStatus), errors (list of dict), warnings (list of str), is_duplicate (bool), duplicate_reason (str)
        """
        errors = []
        warnings = []
        is_duplicate = False
        duplicate_reason = ""

        if self.import_type == ImportType.STUDENTS:
            status, errors, warnings, is_duplicate, duplicate_reason = self._validate_student(
                row_number, parsed_data, seen_keys
            )
        elif self.import_type == ImportType.COURSES:
            status, errors, warnings, is_duplicate, duplicate_reason = self._validate_course(
                row_number, parsed_data, seen_keys
            )
        elif self.import_type == ImportType.CO_PO_MAPPINGS:
            status, errors, warnings, is_duplicate, duplicate_reason = self._validate_co_po(
                row_number, parsed_data, seen_keys
            )
        elif self.import_type == ImportType.EXAM_RESULTS:
            status, errors, warnings, is_duplicate, duplicate_reason = self._validate_exam_result(
                row_number, parsed_data, seen_keys
            )
        elif self.import_type == ImportType.FACULTY_ASSIGNMENTS:
            status, errors, warnings, is_duplicate, duplicate_reason = self._validate_faculty_assignment(
                row_number, parsed_data, seen_keys
            )
        else:
            errors.append({'field': 'import_type', 'message': f"Unsupported import type: {self.import_type}"})
            status = RowStatus.ERROR

        return status, errors, warnings, is_duplicate, duplicate_reason

    def _resolve_scheme(self, scheme_val):
        if not scheme_val:
            return self.default_scheme
        scheme_str = str(scheme_val).strip()
        if scheme_str.isdigit() and int(scheme_str) in self._schemes_by_year:
            return self._schemes_by_year[int(scheme_str)]
        if scheme_str.upper() in self._schemes_by_name:
            return self._schemes_by_name[scheme_str.upper()]
        # Try finding by year inside string
        digits = re.findall(r'\d{4}', scheme_str)
        if digits and int(digits[0]) in self._schemes_by_year:
            return self._schemes_by_year[int(digits[0])]
        return self.default_scheme

    def _validate_student(self, row_num, data, seen_keys):
        errors = []
        warnings = []
        usn = (data.get('usn') or "").strip().upper()
        first_name = (data.get('first_name') or "").strip()
        program_code = (data.get('program_code') or "").strip().upper()

        if not usn:
            errors.append({'field': 'usn', 'message': "USN is required and cannot be blank."})
        if not first_name:
            errors.append({'field': 'first_name', 'message': "First name / student name is required."})

        # Program lookup
        program = self._programs.get(program_code) if program_code else self.default_program
        if not program:
            errors.append({'field': 'program_code', 'message': f"Program '{program_code}' not found."})

        # Scheme lookup
        scheme = self._resolve_scheme(data.get('scheme_year'))
        if not scheme:
            errors.append({'field': 'scheme_year', 'message': "Could not resolve regulation scheme. Please specify scheme."})

        # Duplicate checking
        if usn:
            if usn in seen_keys:
                return RowStatus.DUPLICATE, errors, warnings, True, f"Duplicate USN '{usn}' appears multiple times in uploaded file."
            seen_keys.add(usn)

            if StudentProfile.objects.filter(usn__iexact=usn).exists():
                return RowStatus.DUPLICATE, errors, warnings, True, f"Student with USN '{usn}' already exists in institutional database."

        if errors:
            return RowStatus.ERROR, errors, warnings, False, ""

        return RowStatus.VALID, errors, warnings, False, ""

    def _validate_course(self, row_num, data, seen_keys):
        errors = []
        warnings = []
        code = (data.get('code') or "").strip().upper()
        title = (data.get('title') or "").strip()
        dept_code = (data.get('department_code') or "").strip().upper()

        if not code:
            errors.append({'field': 'code', 'message': "Course code is required."})
        if not title:
            errors.append({'field': 'title', 'message': "Course title is required."})

        dept = self._departments.get(dept_code)
        if not dept:
            errors.append({'field': 'department_code', 'message': f"Department '{dept_code}' not found."})

        scheme = self._resolve_scheme(data.get('scheme_year'))
        if not scheme:
            errors.append({'field': 'scheme_year', 'message': "Scheme could not be determined. Please assign a regulation scheme."})

        # Semester check
        sem_val = data.get('semester')
        try:
            sem = int(sem_val)
            if not (1 <= sem <= 8):
                errors.append({'field': 'semester', 'message': "Semester must be between 1 and 8."})
        except (ValueError, TypeError):
            errors.append({'field': 'semester', 'message': "Semester must be a valid integer between 1 and 8."})

        # Credits check
        credits_val = data.get('credits')
        try:
            credits = float(credits_val)
            if credits <= 0:
                errors.append({'field': 'credits', 'message': "Credits must be greater than 0."})
        except (ValueError, TypeError):
            errors.append({'field': 'credits', 'message': "Credits must be a valid positive number."})

        # Duplicate checking
        if code and scheme:
            dup_key = f"{code}_{scheme.id}"
            if dup_key in seen_keys:
                return RowStatus.DUPLICATE, errors, warnings, True, f"Course '{code}' for Scheme '{scheme.name}' repeated in file."
            seen_keys.add(dup_key)

            if Course.objects.filter(code__iexact=code, scheme=scheme).exists():
                return RowStatus.DUPLICATE, errors, warnings, True, f"Course '{code}' already exists under scheme '{scheme.name}'."

        if errors:
            return RowStatus.ERROR, errors, warnings, False, ""

        return RowStatus.VALID, errors, warnings, False, ""

    def _validate_co_po(self, row_num, data, seen_keys):
        """
        Validates historical Course Outcome definitions and CO-PO matrix correlations.
        Preserves 11-PO vs 12-PO framework coexistence:
        - Pre-2025 schemes: 12-PO framework (PO1 - PO12).
        - 2025+ schemes: 11-PO framework (PO1 - PO11). PO12 is flagged as invalid!
        """
        errors = []
        warnings = []
        course_code = (data.get('course_code') or "").strip().upper()
        co_code = (data.get('co_code') or "").strip().upper()
        co_desc = (data.get('co_description') or "").strip()
        po_code = (data.get('po_code') or "").strip().upper()
        map_level_val = data.get('mapping_level')

        if not course_code:
            errors.append({'field': 'course_code', 'message': "Course code is required."})
        if not co_code:
            errors.append({'field': 'co_code', 'message': "CO code is required (e.g. CO1)."})
        if not co_desc:
            errors.append({'field': 'co_description', 'message': "CO statement / description is required."})
        if not po_code:
            errors.append({'field': 'po_code', 'message': "Target PO code is required (e.g. PO1, PO12)."})

        # Resolve course
        course = None
        if course_code:
            course = Course.objects.filter(code__iexact=course_code).select_related('scheme').first()
            if not course:
                errors.append({'field': 'course_code', 'message': f"Course '{course_code}' does not exist in curriculum catalogue."})

        # Validate PO & Outcome Framework Preservation
        if course and po_code:
            scheme = course.scheme
            is_11_po_scheme = (scheme.outcome_framework == OutcomeFrameworkType.FRAMEWORK_11_PO)

            po_match = re.match(r'^PO([1-9]|1[0-2])$', po_code)
            if not po_match:
                errors.append({'field': 'po_code', 'message': f"Invalid PO code '{po_code}'. Must be between PO1 and PO12."})
            else:
                po_num = int(po_match.group(1))
                if is_11_po_scheme and po_num > 11:
                    errors.append({
                        'field': 'po_code',
                        'message': f"PO{po_num} is not valid for 2025+ scheme '{scheme.name}' which strictly uses the 11-PO outcome framework."
                    })
                elif not is_11_po_scheme and po_num > 12:
                    errors.append({
                        'field': 'po_code',
                        'message': f"PO{po_num} exceeds 12-PO outcome framework bounds."
                    })

        # Mapping level check
        try:
            level = int(map_level_val)
            if level not in (1, 2, 3):
                errors.append({'field': 'mapping_level', 'message': "Mapping correlation level must be 1 (Low), 2 (Medium), or 3 (High)."})
        except (ValueError, TypeError):
            errors.append({'field': 'mapping_level', 'message': "Mapping level must be an integer (1, 2, or 3)."})

        # Duplicate checking
        if course and co_code and po_code:
            dup_key = f"{course.id}_{co_code}_{po_code}"
            if dup_key in seen_keys:
                return RowStatus.DUPLICATE, errors, warnings, True, f"Mapping for {course_code} {co_code} -> {po_code} duplicated in file."
            seen_keys.add(dup_key)

            # Check if mapping already exists in database
            co = CourseOutcome.objects.filter(course=course, code=co_code).first()
            if co:
                po = ProgramOutcome.objects.filter(code=po_code, framework_type=course.scheme.outcome_framework).first()
                if po and COPOMapping.objects.filter(course_outcome=co, program_outcome=po).exists():
                    return RowStatus.DUPLICATE, errors, warnings, True, f"Mapping {course_code} {co_code} -> {po_code} already exists in database."

        if errors:
            return RowStatus.ERROR, errors, warnings, False, ""

        return RowStatus.VALID, errors, warnings, False, ""

    def _validate_exam_result(self, row_num, data, seen_keys):
        errors = []
        warnings = []
        usn = (data.get('usn') or "").strip().upper()
        course_code = (data.get('course_code') or "").strip().upper()
        cie_val = data.get('cie_marks')
        see_val = data.get('see_marks')

        if not usn:
            errors.append({'field': 'usn', 'message': "USN is required."})
        if not course_code:
            errors.append({'field': 'course_code', 'message': "Course code is required."})

        # Student lookup
        student = StudentProfile.objects.filter(usn__iexact=usn).first() if usn else None
        if usn and not student:
            errors.append({'field': 'usn', 'message': f"Student with USN '{usn}' not found."})

        # Course lookup
        course = Course.objects.filter(code__iexact=course_code).first() if course_code else None
        if course_code and not course:
            errors.append({'field': 'course_code', 'message': f"Course '{course_code}' not found."})

        # Marks validation
        try:
            cie = float(cie_val)
            if cie < 0:
                errors.append({'field': 'cie_marks', 'message': "CIE marks cannot be negative."})
            if course and cie > float(course.total_cie_marks):
                errors.append({'field': 'cie_marks', 'message': f"CIE marks ({cie}) exceed course max ({course.total_cie_marks})."})
        except (ValueError, TypeError):
            errors.append({'field': 'cie_marks', 'message': "CIE marks must be a valid number."})

        try:
            see = float(see_val)
            if see < 0:
                errors.append({'field': 'see_marks', 'message': "SEE marks cannot be negative."})
            if course and see > float(course.total_see_marks):
                errors.append({'field': 'see_marks', 'message': f"SEE marks ({see}) exceed course max ({course.total_see_marks})."})
        except (ValueError, TypeError):
            errors.append({'field': 'see_marks', 'message': "SEE marks must be a valid number."})

        # Duplicate checking
        if student and course:
            dup_key = f"{student.id}_{course.id}"
            if dup_key in seen_keys:
                return RowStatus.DUPLICATE, errors, warnings, True, f"Exam result for student '{usn}' in course '{course_code}' duplicated in file."
            seen_keys.add(dup_key)

            if CourseExamResult.objects.filter(student=student, course=course).exists():
                return RowStatus.DUPLICATE, errors, warnings, True, f"Exam result for student '{usn}' in course '{course_code}' already exists."

        if errors:
            return RowStatus.ERROR, errors, warnings, False, ""

        return RowStatus.VALID, errors, warnings, False, ""

    def _validate_faculty_assignment(self, row_num, data, seen_keys):
        errors = []
        warnings = []
        emp_id = (data.get('employee_id') or "").strip().upper()
        course_code = (data.get('course_code') or "").strip().upper()

        if not emp_id:
            errors.append({'field': 'employee_id', 'message': "Employee ID is required."})
        if not course_code:
            errors.append({'field': 'course_code', 'message': "Course code is required."})

        faculty = FacultyProfile.objects.filter(employee_id__iexact=emp_id).first() if emp_id else None
        if emp_id and not faculty:
            errors.append({'field': 'employee_id', 'message': f"Faculty with Employee ID '{emp_id}' not found."})

        course = Course.objects.filter(code__iexact=course_code).first() if course_code else None
        if course_code and not course:
            errors.append({'field': 'course_code', 'message': f"Course '{course_code}' not found."})

        if faculty and course:
            dup_key = f"{faculty.id}_{course.id}"
            if dup_key in seen_keys:
                return RowStatus.DUPLICATE, errors, warnings, True, f"Assignment for faculty '{emp_id}' and course '{course_code}' duplicated in file."
            seen_keys.add(dup_key)

        if errors:
            return RowStatus.ERROR, errors, warnings, False, ""

        return RowStatus.VALID, errors, warnings, False, ""
