import re
from apps.historical_import.models import ImportType

SCHEMA_DEFINITIONS = {
    ImportType.STUDENTS: {
        'title': 'Historical Students & Admissions',
        'fields': {
            'usn': {
                'label': 'USN / University Seat Number',
                'required': True,
                'aliases': ['usn', 'univ_roll', 'roll_no', 'seat_number', 'student_id', 'univ_seat_no', 'reg_no', 'registration_number']
            },
            'first_name': {
                'label': 'First Name / Student Name',
                'required': True,
                'aliases': ['first_name', 'name', 'student_name', 'fname', 'full_name', 'candidate_name']
            },
            'last_name': {
                'label': 'Last Name',
                'required': False,
                'aliases': ['last_name', 'surname', 'lname']
            },
            'program_code': {
                'label': 'Program Code (e.g. CSE, ECE)',
                'required': True,
                'aliases': ['program', 'program_code', 'branch', 'dept_code', 'department']
            },
            'scheme_year': {
                'label': 'Regulation Scheme Year (e.g. 2018, 2021, 2025)',
                'required': False,
                'aliases': ['scheme', 'scheme_year', 'regulation', 'vtu_scheme', 'scheme_name']
            },
            'cohort_year': {
                'label': 'Cohort / Admission Batch Year (e.g. 2021)',
                'required': False,
                'aliases': ['cohort', 'cohort_year', 'admission_batch', 'batch_year', 'batch']
            },
            'admission_year': {
                'label': 'Admission Year',
                'required': False,
                'aliases': ['admission_year', 'year_of_admission', 'admitted_year']
            },
            'section_name': {
                'label': 'Section Name (e.g. A, B)',
                'required': False,
                'aliases': ['section', 'sec', 'class_section']
            },
            'quota': {
                'label': 'Admission Quota (KCET, COMEDK, MANAGEMENT, GOVT, LATERAL)',
                'required': False,
                'aliases': ['quota', 'admission_quota', 'seat_quota']
            },
            'category': {
                'label': 'Social Category (GM, SC, ST, 1G, 2A, 2B, 3A, 3B)',
                'required': False,
                'aliases': ['category', 'caste_category', 'reservation_category', 'caste']
            },
            'email': {
                'label': 'Email Address',
                'required': False,
                'aliases': ['email', 'email_address', 'mail', 'student_email']
            },
            'phone': {
                'label': 'Phone / Mobile Number',
                'required': False,
                'aliases': ['phone', 'mobile', 'contact_number', 'contact', 'phone_number']
            },
            'current_semester': {
                'label': 'Current / Final Semester (1-8)',
                'required': False,
                'aliases': ['current_semester', 'semester', 'sem', 'current_sem']
            },
        }
    },
    ImportType.COURSES: {
        'title': 'Historical Course Catalog',
        'fields': {
            'code': {
                'label': 'Course Code (e.g. 18CS51, 21CS32)',
                'required': True,
                'aliases': ['code', 'course_code', 'subject_code', 'sub_code']
            },
            'title': {
                'label': 'Course Title / Subject Name',
                'required': True,
                'aliases': ['title', 'course_title', 'subject_name', 'course_name', 'name']
            },
            'department_code': {
                'label': 'Department Code (e.g. CSE, ECE, BASIC_SCI)',
                'required': True,
                'aliases': ['department', 'department_code', 'dept', 'branch']
            },
            'scheme_year': {
                'label': 'Scheme Year (e.g. 2018, 2021, 2025)',
                'required': False,
                'aliases': ['scheme', 'scheme_year', 'regulation_year', 'regulation', 'vtu_scheme']
            },
            'semester': {
                'label': 'Semester (1 - 8)',
                'required': True,
                'aliases': ['semester', 'sem', 'term']
            },
            'course_type': {
                'label': 'Course Type (THEORY, PRACTICAL, INTEGRATED, PROJECT, SEMINAR)',
                'required': False,
                'aliases': ['type', 'course_type', 'subject_type']
            },
            'credits': {
                'label': 'Credits',
                'required': True,
                'aliases': ['credits', 'credit', 'cr']
            },
            'lecture_hours': {
                'label': 'Lecture Hours (L)',
                'required': False,
                'aliases': ['lecture_hours', 'l', 'lecture']
            },
            'tutorial_hours': {
                'label': 'Tutorial Hours (T)',
                'required': False,
                'aliases': ['tutorial_hours', 't', 'tutorial']
            },
            'practical_hours': {
                'label': 'Practical Hours (P)',
                'required': False,
                'aliases': ['practical_hours', 'p', 'practical']
            },
            'cie_max_marks': {
                'label': 'CIE Max Marks (e.g. 40 or 50)',
                'required': False,
                'aliases': ['cie_max', 'cie_max_marks', 'ia_max', 'internal_max']
            },
            'see_max_marks': {
                'label': 'SEE Max Marks (e.g. 60 or 50 or 100)',
                'required': False,
                'aliases': ['see_max', 'see_max_marks', 'external_max', 'theory_max']
            },
        }
    },
    ImportType.CO_PO_MAPPINGS: {
        'title': 'Historical CO Definitions & CO-PO Mappings (11-PO/12-PO)',
        'fields': {
            'course_code': {
                'label': 'Course Code (e.g. 18CS51)',
                'required': True,
                'aliases': ['course_code', 'code', 'subject_code', 'sub_code']
            },
            'co_code': {
                'label': 'CO Code (e.g. CO1, CO2)',
                'required': True,
                'aliases': ['co_code', 'co', 'outcome_code', 'co_num']
            },
            'co_description': {
                'label': 'CO Description / Statement',
                'required': True,
                'aliases': ['co_description', 'description', 'statement', 'co_statement', 'co_text', 'outcome_statement']
            },
            'bloom_level': {
                'label': 'Bloom Level (REMEMBER, UNDERSTAND, APPLY, ANALYZE, EVALUATE, CREATE)',
                'required': False,
                'aliases': ['bloom_level', 'bloom', 'level', 'taxonomic_level', 'bt_level']
            },
            'target_percentage': {
                'label': 'Target Attainment % (e.g. 60)',
                'required': False,
                'aliases': ['target', 'target_percentage', 'target_percent', 'threshold']
            },
            'po_code': {
                'label': 'Target PO Code (PO1 - PO12)',
                'required': True,
                'aliases': ['po_code', 'po', 'program_outcome', 'outcome']
            },
            'mapping_level': {
                'label': 'Correlation Level (1=Low, 2=Medium, 3=High)',
                'required': True,
                'aliases': ['mapping_level', 'correlation', 'level', 'weight', 'score', 'correlation_level']
            },
            'pso_code': {
                'label': 'Optional PSO Code (e.g. PSO1, PSO2)',
                'required': False,
                'aliases': ['pso_code', 'pso', 'program_specific_outcome']
            },
        }
    },
    ImportType.EXAM_RESULTS: {
        'title': 'Historical Assessment Marks & Exam Results',
        'fields': {
            'usn': {
                'label': 'Student USN',
                'required': True,
                'aliases': ['usn', 'univ_roll', 'student_id', 'roll_no']
            },
            'course_code': {
                'label': 'Course Code',
                'required': True,
                'aliases': ['course_code', 'code', 'subject_code']
            },
            'academic_year_code': {
                'label': 'Academic Year (e.g. 2021-2022)',
                'required': False,
                'aliases': ['academic_year', 'ay', 'year', 'exam_year']
            },
            'semester': {
                'label': 'Semester (1 - 8)',
                'required': True,
                'aliases': ['semester', 'sem', 'term']
            },
            'cie_marks': {
                'label': 'CIE Marks Obtained',
                'required': True,
                'aliases': ['cie_marks', 'cie', 'ia_marks', 'internal_marks', 'total_cie']
            },
            'see_marks': {
                'label': 'SEE Marks Obtained',
                'required': True,
                'aliases': ['see_marks', 'see', 'external_marks', 'theory_marks', 'exam_marks']
            },
            'grade': {
                'label': 'Grade (S, A, B, C, D, E, F)',
                'required': False,
                'aliases': ['grade', 'letter_grade', 'final_grade']
            },
            'result_status': {
                'label': 'Result Status (PASS, FAIL, ABSENT, WITHHELD)',
                'required': False,
                'aliases': ['result_status', 'status', 'result', 'pass_fail']
            },
        }
    },
    ImportType.FACULTY_ASSIGNMENTS: {
        'title': 'Historical Faculty Course Assignments',
        'fields': {
            'employee_id': {
                'label': 'Faculty Employee ID',
                'required': True,
                'aliases': ['employee_id', 'emp_id', 'faculty_id', 'staff_id', 'instructor_id']
            },
            'faculty_name': {
                'label': 'Faculty Name',
                'required': False,
                'aliases': ['faculty_name', 'name', 'teacher_name', 'staff_name', 'instructor_name']
            },
            'course_code': {
                'label': 'Course Code',
                'required': True,
                'aliases': ['course_code', 'code', 'subject_code']
            },
            'academic_year_code': {
                'label': 'Academic Year (e.g. 2021-2022)',
                'required': False,
                'aliases': ['academic_year', 'ay', 'year']
            },
            'semester': {
                'label': 'Semester (1 - 8)',
                'required': True,
                'aliases': ['semester', 'sem']
            },
            'section_name': {
                'label': 'Section (e.g. A, B)',
                'required': False,
                'aliases': ['section', 'sec', 'class_section']
            },
            'is_primary': {
                'label': 'Is Primary Instructor? (True/False)',
                'required': False,
                'aliases': ['is_primary', 'primary', 'course_coordinator']
            },
        }
    }
}


def normalize_header(header):
    """Normalize string for fuzzy header comparison."""
    if not header:
        return ""
    h = str(header).lower().strip()
    h = re.sub(r'[\s\-_\./\\]+', '_', h)
    return h


def auto_map_columns(import_type, file_headers):
    """
    Intelligently suggests a mapping from file headers to target schema fields.
    Returns:
        dict: {target_field: matching_file_header or ""}
    """
    schema = SCHEMA_DEFINITIONS.get(import_type, {}).get('fields', {})
    mapping = {}
    normalized_headers = {normalize_header(h): h for h in file_headers}

    for field_name, field_meta in schema.items():
        matched_header = ""
        # 1. Exact match on field_name
        if field_name in normalized_headers:
            matched_header = normalized_headers[field_name]
        else:
            # 2. Check aliases
            for alias in field_meta.get('aliases', []):
                norm_alias = normalize_header(alias)
                if norm_alias in normalized_headers:
                    matched_header = normalized_headers[norm_alias]
                    break
            
            # 3. Substring matching if still unmatched
            if not matched_header:
                for norm_h, orig_h in normalized_headers.items():
                    if any(normalize_header(a) == norm_h for a in field_meta.get('aliases', [])):
                        matched_header = orig_h
                        break

        mapping[field_name] = matched_header

    return mapping


def validate_column_mapping(import_type, mapping):
    """
    Validates that all required fields for this import type have been mapped to a valid column.
    Returns:
        is_valid (bool), missing_required_fields (list of str)
    """
    schema = SCHEMA_DEFINITIONS.get(import_type, {}).get('fields', {})
    missing = []

    for field_name, field_meta in schema.items():
        if field_meta.get('required', False):
            mapped_col = mapping.get(field_name, "")
            if not mapped_col or not str(mapped_col).strip():
                missing.append(field_meta.get('label', field_name))

    return (len(missing) == 0), missing
