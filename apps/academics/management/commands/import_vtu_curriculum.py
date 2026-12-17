"""
Idempotent management command to import official VTU 2022 and 2025 Scheme curricula
across the six approved B.E. engineering branches (EC, ME, CV, CSE, EEE, CSE-AIML).
"""

import json
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.academics.models import (
    Course,
    MOOCElectiveOption,
    ProgramCurriculumCourse,
)
from apps.institution.models import (
    AcademicRegulationScheme,
    Department,
    DepartmentType,
    Institution,
    OutcomeFrameworkType,
    Program,
    Semester,
    TermType,
    VerificationStatus,
)
from apps.obe.models import CourseOutcome, ProgramOutcome


LEGACY_PRESERVED_CODES = {
    '21CS32', '22CS51', '22CS52', '25CS101', '25CS102', '18CS71', '18CS72', '18CS73',
}

DEPARTMENT_SPECS = [
    ('BSH', 'Basic Sciences & Humanities', DepartmentType.BASIC_SCIENCES, 2005),
    ('CSE', 'Computer Science & Engineering', DepartmentType.ENGINEERING, 2005),
    ('ECE', 'Electronics & Communication Engineering', DepartmentType.ENGINEERING, 2005),
    ('ME', 'Mechanical Engineering', DepartmentType.ENGINEERING, 2005),
    ('CV', 'Civil Engineering', DepartmentType.ENGINEERING, 2010),
    ('EEE', 'Electrical & Electronics Engineering', DepartmentType.ENGINEERING, 2010),
    ('AIML', 'Computer Science & Engineering (AI & ML)', DepartmentType.ENGINEERING, 2022),
]

PROGRAM_SPECS = [
    {
        'code': 'BE-ECE',
        'department_code': 'ECE',
        'name': 'Bachelor of Engineering in Electronics & Communication Engineering',
        'vtu_branch_code': 'EC',
        'official_vtu_name': 'Electronics & Communication Engineering',
        'vtu_stream': 'EEE Stream',
    },
    {
        'code': 'BE-ME',
        'department_code': 'ME',
        'name': 'Bachelor of Engineering in Mechanical Engineering',
        'vtu_branch_code': 'ME',
        'official_vtu_name': 'Mechanical Engineering',
        'vtu_stream': 'Mechanical Stream',
    },
    {
        'code': 'BE-CV',
        'department_code': 'CV',
        'name': 'Bachelor of Engineering in Civil Engineering',
        'vtu_branch_code': 'CV',
        'official_vtu_name': 'Civil Engineering',
        'vtu_stream': 'Civil Stream',
    },
    {
        'code': 'BE-CSE',
        'department_code': 'CSE',
        'name': 'Bachelor of Engineering in Computer Science & Engineering',
        'vtu_branch_code': 'CS',
        'official_vtu_name': 'Computer Science & Engineering',
        'vtu_stream': 'CSE Stream',
    },
    {
        'code': 'BE-EEE',
        'department_code': 'EEE',
        'name': 'Bachelor of Engineering in Electrical and Electronics Engineering',
        'vtu_branch_code': 'EE',
        'official_vtu_name': 'Electrical & Electronics Engineering',
        'vtu_stream': 'EEE Stream',
    },
    {
        'code': 'BE-CSE-AIML',
        'department_code': 'AIML',
        'name': 'Bachelor of Engineering in CSE (Artificial Intelligence and Machine Learning)',
        'vtu_branch_code': 'CI',
        'official_vtu_name': 'CSE(Artificial Intelligence & Machine Learning)',
        'vtu_stream': 'CSE Stream',
    },
]

SCHEME_SPECS = {
    '2022_scheme': {
        'name': 'VTU 2022 Scheme',
        'scheme_year': 2022,
        'outcome_framework': OutcomeFrameworkType.FRAMEWORK_12_PO,
        'total_credits_required': 160,
        'min_passing_cgpa': Decimal('5.00'),
        'credit_framework': 'CBCS',
        'additional_skill_labs_required': 0,
        'aicte_activity_points_regular': 100,
        'requires_ipcc_split_cie_pass': False,
        'grading_system_summary': (
            'VTU 2022 CBCS Regulations: 160 credits, minimum passing CGPA 5.00, '
            '40% minimum in CIE and 35% in SEE (40% aggregate), 100 AICTE Activity Points (regular).'
        ),
        'source_document_title': 'VTU 2022 Scheme B.E./B.Tech. Syllabus & Regulations',
    },
    '2025_scheme': {
        'name': 'VTU 2025 Scheme',
        'scheme_year': 2025,
        'outcome_framework': OutcomeFrameworkType.FRAMEWORK_11_PO,
        'total_credits_required': 160,
        'min_passing_cgpa': Decimal('4.00'),
        'credit_framework': 'NCrF',
        'additional_skill_labs_required': 5,
        'aicte_activity_points_regular': 100,
        'requires_ipcc_split_cie_pass': True,
        'grading_system_summary': (
            'VTU 2025 NCrF Regulations: 160 credits + 5 offline Skill Labs, minimum passing CGPA 4.00, '
            'IPCC split CIE pass requirement (Theory CIE >= 40% & Lab CIE >= 40%), '
            'minimum 11-PO NBA/Washington Accord framework.'
        ),
        'source_document_title': 'VTU 2025 Scheme B.E./B.Tech. Outcome-Based NCrF Regulations',
    },
}

PO_12_DEFS = [
    (1, 'Engineering Knowledge', 'Apply the knowledge of mathematics, science, engineering fundamentals, and an engineering specialization to the solution of complex engineering problems.'),
    (2, 'Problem Analysis', 'Identify, formulate, review research literature, and analyze complex engineering problems reaching substantiated conclusions using first principles of mathematics, natural sciences, and engineering sciences.'),
    (3, 'Design/Development of Solutions', 'Design solutions for complex engineering problems and design system components or processes that meet the specified needs with appropriate consideration for the public health and safety, and the cultural, societal, and environmental considerations.'),
    (4, 'Conduct Investigations of Complex Problems', 'Use research-based knowledge and research methods including design of experiments, analysis and interpretation of data, and synthesis of the information to provide valid conclusions.'),
    (5, 'Modern Tool Usage', 'Create, select, and apply appropriate techniques, resources, and modern engineering and IT tools including prediction and modeling to complex engineering activities with an understanding of the limitations.'),
    (6, 'The Engineer and Society', 'Apply reasoning informed by the contextual knowledge to assess societal, health, safety, legal and cultural issues and the consequent responsibilities relevant to the professional engineering practice.'),
    (7, 'Environment and Sustainability', 'Understand the impact of the professional engineering solutions in societal and environmental contexts, and demonstrate the knowledge of, and need for sustainable development.'),
    (8, 'Ethics', 'Apply ethical principles and commit to professional ethics and responsibilities and norms of the engineering practice.'),
    (9, 'Individual and Team Work', 'Function effectively as an individual, and as a member or leader in diverse teams, and in multidisciplinary settings.'),
    (10, 'Communication', 'Communicate effectively on complex engineering activities with the engineering community and with society at large, such as, being able to comprehend and write effective reports and design documentation, make effective presentations, and give and receive clear instructions.'),
    (11, 'Project Management and Finance', 'Demonstrate knowledge and understanding of the engineering and management principles and apply these to one’s own work, as a member and leader in a team, to manage projects and in multidisciplinary environments.'),
    (12, 'Life-long Learning', 'Recognize the need for, and have the preparation and ability to engage in independent and life-long learning in the broadest context of technological change.'),
]

PO_11_DEFS = [
    (1, 'Engineering Knowledge', 'Apply knowledge of mathematics, science, computing, and engineering fundamentals to solve complex technological challenges.'),
    (2, 'Problem Analysis', 'Formulate, research, and evaluate complex computational and engineering problems using verified principles.'),
    (3, 'Design & Innovation of Solutions', 'Architect sustainable, secure, and resilient system solutions addressing public welfare, societal, and environmental parameters.'),
    (4, 'Scientific & Engineering Investigations', 'Design experiments, analyze complex multi-dimensional datasets, and derive substantiated technical conclusions.'),
    (5, 'Modern Tools & Digital Technologies', 'Select and leverage state-of-the-art software tools, emulation frameworks, and AI-assisted engineering instruments responsibly.'),
    (6, 'Societal, Legal & Environmental Impact', 'Evaluate societal, ethical, legal, and environmental consequences of technological implementations.'),
    (7, 'Professional Ethics & Digital Integrity', 'Uphold highest standards of engineering ethics, data privacy, and intellectual property compliance.'),
    (8, 'Collaborative Teamwork & Inclusive Leadership', 'Collaborate and lead effectively in diverse, multi-disciplinary, and cross-functional teams.'),
    (9, 'Technical & Professional Communication', 'Articulate technical ideas with precision through technical documentation, system blueprints, and executive presentations.'),
    (10, 'Project Engineering & Resource Management', 'Apply engineering economics, agile methodologies, and resource optimization to deliver sustainable projects.'),
    (11, 'Adaptive & Self-Directed Learning', 'Demonstrate continuous curiosity and adaptive self-learning to master emerging technologies throughout professional life.'),
]


class Command(BaseCommand):
    help = (
        "Idempotently imports official VTU 2022 (12-PO) and 2025 (11-PO) B.E. curricula for "
        "EC, ME, CV, CSE, EEE, and CSE(AI&ML) without overwriting legacy records or inventing CO-PO mappings."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--dataset',
            default=str(Path(settings.BASE_DIR) / 'apps' / 'academics' / 'data' / 'vtu_curriculum_dataset.json'),
            help='Path to the extracted VTU curriculum JSON dataset.',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Validate and simulate import inside a rolled-back transaction.',
        )

    def handle(self, *args, **options):
        dataset_path = Path(options['dataset'])
        if not dataset_path.exists():
            raise CommandError(f"Dataset file not found: {dataset_path}")

        dataset = json.loads(dataset_path.read_text(encoding='utf-8'))
        dry_run = options['dry_run']

        counts = {
            'departments_created': 0,
            'programs_created': 0,
            'courses_created': 0,
            'courses_updated': 0,
            'legacy_skipped': 0,
            'cos_created': 0,
            'cos_updated': 0,
            'mappings_created': 0,
            'mappings_updated': 0,
            'moocs_created': 0,
            'moocs_updated': 0,
            'pos_created': 0,
        }

        with transaction.atomic():
            institution = self._ensure_institution()
            departments = self._ensure_departments(institution, counts)
            programs = self._ensure_programs(departments, counts)
            schemes = self._ensure_schemes()
            self._ensure_program_outcomes(schemes, counts)

            courses_by_key = {}
            for entry in dataset.get('courses', []):
                code = entry['code']
                scheme_key = entry['scheme']
                if code in LEGACY_PRESERVED_CODES:
                    counts['legacy_skipped'] += 1
                    continue

                scheme_obj = schemes[scheme_key]
                dept_obj = departments[entry['department_code']]
                is_withdrawn = bool(entry.get('is_withdrawn', False))

                defaults = {
                    'title': entry['title'][:300],
                    'department': dept_obj,
                    'course_type': entry['course_type'][:10],
                    'is_common_course': bool(entry.get('is_common_course', False)),
                    'vtu_stream_scope': entry.get('vtu_stream_scope', '')[:120],
                    'vtu_category_label': entry.get('vtu_category_label', '')[:40],
                    'credits': int(entry.get('credits', 3)),
                    'lecture_hours': int(entry.get('lecture_hours', 0)),
                    'tutorial_hours': int(entry.get('tutorial_hours', 0)),
                    'practical_hours': int(entry.get('practical_hours', 0)),
                    'pedagogy_hours': entry.get('pedagogy_hours', '')[:150],
                    'exam_hours': entry.get('exam_hours', '')[:30],
                    'exam_type': entry.get('exam_type', '')[:80],
                    'total_cie_marks': int(entry.get('total_cie_marks', 50)),
                    'total_see_marks': int(entry.get('total_see_marks', 50)),
                    'total_marks': int(entry.get('total_marks', 100)),
                    'prerequisites': entry.get('prerequisites', ''),
                    'course_objectives': entry.get('course_objectives', ''),
                    'syllabus_summary': entry.get('syllabus_summary', ''),
                    'syllabus_modules': entry.get('syllabus_modules', []),
                    'practical_details': entry.get('practical_details', ''),
                    'textbooks': entry.get('textbooks', []),
                    'reference_books': entry.get('reference_books', []),
                    'web_resources': entry.get('web_resources', ''),
                    'assessment_pattern': entry.get('assessment_pattern', ''),
                    'source_document': entry.get('source_document', '')[:255],
                    'source_page_range': entry.get('source_page_range', '')[:50],
                    'is_withdrawn': is_withdrawn,
                    'is_active': bool(entry.get('is_active', not is_withdrawn)) and not is_withdrawn,
                    'source_notes': entry.get('source_notes', ''),
                }

                course_obj, created = Course.objects.update_or_create(
                    code=code[:40],
                    scheme=scheme_obj,
                    defaults=defaults,
                )
                courses_by_key[(scheme_key, code)] = course_obj
                if created:
                    counts['courses_created'] += 1
                else:
                    counts['courses_updated'] += 1

                for co in entry.get('course_outcomes', []):
                    _, co_created = CourseOutcome.objects.update_or_create(
                        course=course_obj,
                        code=co['code'][:10],
                        defaults={
                            'number': int(co['number']),
                            'statement': co['statement'],
                            'bloom_level': co.get('bloom_level', 'L2')[:5],
                            'is_active': not is_withdrawn,
                        },
                    )
                    if co_created:
                        counts['cos_created'] += 1
                    else:
                        counts['cos_updated'] += 1

            for m in dataset.get('curriculum_mappings', []):
                course_obj = courses_by_key.get((m['scheme'], m['course_code']))
                if not course_obj:
                    continue
                prog_obj = programs[m['program_code']]
                scheme_obj = schemes[m['scheme']]

                _, m_created = ProgramCurriculumCourse.objects.update_or_create(
                    program=prog_obj,
                    scheme=scheme_obj,
                    semester_number=int(m['semester_number']),
                    course=course_obj,
                    cycle=m.get('cycle', 'ALL')[:10],
                    defaults={
                        'slot_label': m.get('slot_label', '')[:40],
                        'course_category': m.get('course_category', '')[:40],
                        'scheme_credits': m.get('scheme_credits'),
                        'scheme_ltp': m.get('scheme_ltp', '')[:40],
                        'is_mandatory': bool(m.get('is_mandatory', True)),
                        'elective_group': m.get('elective_group', '')[:60],
                        'has_published_syllabus': bool(m.get('has_published_syllabus', True)),
                        'notes': m.get('notes', '')[:255],
                    },
                )
                if m_created:
                    counts['mappings_created'] += 1
                else:
                    counts['mappings_updated'] += 1

            for mooc in dataset.get('mooc_electives', []):
                scheme_obj = schemes[mooc['scheme']]
                prog_obj = programs[mooc['program_code']]
                _, mo_created = MOOCElectiveOption.objects.update_or_create(
                    scheme=scheme_obj,
                    program=prog_obj,
                    semester_number=int(mooc.get('semester_number', 8)),
                    course_title=mooc['course_title'][:300],
                    duration_weeks=mooc.get('duration_weeks', '')[:40],
                    defaults={
                        'elective_slot': mooc.get('elective_slot', 'OEC / PEC (Online)')[:40],
                        'sme_name': mooc.get('sme_name', '')[:150],
                        'platform': mooc.get('platform', 'NPTEL')[:50] or 'NPTEL',
                        'credits': int(mooc.get('credits', 3)),
                        'fee_type': mooc.get('fee_type', '')[:40],
                        'course_url': mooc.get('course_url', '')[:500],
                        'source_file': mooc.get('source_file', '')[:120],
                    },
                )
                if mo_created:
                    counts['moocs_created'] += 1
                else:
                    counts['moocs_updated'] += 1

            if dry_run:
                transaction.set_rollback(True)

        prefix = '[DRY-RUN] ' if dry_run else ''
        self.stdout.write(self.style.SUCCESS(
            f"{prefix}VTU curriculum import summary:\n"
            f"  Departments created: {counts['departments_created']}\n"
            f"  Programs created:    {counts['programs_created']}\n"
            f"  POs created:         {counts['pos_created']}\n"
            f"  Courses created/upd: {counts['courses_created']} / {counts['courses_updated']} (legacy skipped: {counts['legacy_skipped']})\n"
            f"  COs created/updated: {counts['cos_created']} / {counts['cos_updated']}\n"
            f"  Mappings created/up: {counts['mappings_created']} / {counts['mappings_updated']}\n"
            f"  MOOCs created/upd:   {counts['moocs_created']} / {counts['moocs_updated']}"
        ))

    def _ensure_institution(self):
        inst = Institution.objects.first()
        if inst:
            return inst
        inst, _ = Institution.objects.get_or_create(
            code='1VA',
            defaults={
                'name': 'College of Engineering & Technology',
                'university_affiliation': 'Visvesvaraya Technological University (VTU), Belagavi',
                'address': 'Belagavi Road, Karnataka',
            },
        )
        return inst

    def _ensure_departments(self, institution, counts):
        result = {}
        for code, name, dept_type, est_year in DEPARTMENT_SPECS:
            dept, created = Department.objects.get_or_create(
                code=code,
                defaults={
                    'institution': institution,
                    'name': name,
                    'department_type': dept_type,
                    'established_year': est_year,
                    'is_active': True,
                },
            )
            if created:
                counts['departments_created'] += 1
            result[code] = dept
        return result

    def _ensure_programs(self, departments, counts):
        result = {}
        for spec in PROGRAM_SPECS:
            dept = departments[spec['department_code']]
            prog, created = Program.objects.get_or_create(
                code=spec['code'],
                defaults={
                    'department': dept,
                    'name': spec['name'],
                    'vtu_branch_code': spec['vtu_branch_code'],
                    'official_vtu_name': spec['official_vtu_name'],
                    'vtu_stream': spec['vtu_stream'],
                    'degree_level': 'UG',
                    'duration_years': 4,
                    'total_semesters': 8,
                    'is_active': True,
                },
            )
            if created:
                counts['programs_created'] += 1
            else:
                changed = False
                for fld in ('vtu_branch_code', 'official_vtu_name', 'vtu_stream'):
                    if not getattr(prog, fld):
                        setattr(prog, fld, spec[fld])
                        changed = True
                if changed:
                    prog.save(update_fields=['vtu_branch_code', 'official_vtu_name', 'vtu_stream'])

            for sem_num in range(1, prog.total_semesters + 1):
                Semester.objects.get_or_create(
                    program=prog,
                    number=sem_num,
                    defaults={
                        'name': f'Semester {sem_num}',
                        'term': TermType.ODD if sem_num % 2 == 1 else TermType.EVEN,
                    },
                )
            result[spec['code']] = prog
        return result

    def _ensure_schemes(self):
        result = {}
        for key, spec in SCHEME_SPECS.items():
            scheme = AcademicRegulationScheme.objects.filter(
                scheme_year=spec['scheme_year'],
                outcome_framework=spec['outcome_framework'],
            ).first()
            if not scheme:
                scheme, _ = AcademicRegulationScheme.objects.get_or_create(
                    name=spec['name'],
                    defaults={
                        'scheme_year': spec['scheme_year'],
                        'outcome_framework': spec['outcome_framework'],
                        'total_credits_required': spec['total_credits_required'],
                        'min_passing_cgpa': spec['min_passing_cgpa'],
                        'credit_framework': spec['credit_framework'],
                        'additional_skill_labs_required': spec['additional_skill_labs_required'],
                        'aicte_activity_points_regular': spec['aicte_activity_points_regular'],
                        'requires_ipcc_split_cie_pass': spec['requires_ipcc_split_cie_pass'],
                        'grading_system_summary': spec['grading_system_summary'],
                        'source_document_title': spec['source_document_title'],
                        'issuing_authority': 'Visvesvaraya Technological University (VTU), Belagavi',
                        'verification_status': VerificationStatus.VERIFIED,
                        'is_active_for_admissions': True,
                    },
                )
            else:
                scheme.total_credits_required = spec['total_credits_required']
                scheme.min_passing_cgpa = spec['min_passing_cgpa']
                scheme.credit_framework = spec['credit_framework']
                scheme.additional_skill_labs_required = spec['additional_skill_labs_required']
                scheme.aicte_activity_points_regular = spec['aicte_activity_points_regular']
                scheme.requires_ipcc_split_cie_pass = spec['requires_ipcc_split_cie_pass']
                if not scheme.source_document_title:
                    scheme.source_document_title = spec['source_document_title']
                if not scheme.grading_system_summary:
                    scheme.grading_system_summary = spec['grading_system_summary']
                scheme.save()
            result[key] = scheme
        return result

    def _ensure_program_outcomes(self, schemes, counts):
        for number, title, desc in PO_12_DEFS:
            _, created = ProgramOutcome.objects.get_or_create(
                framework_type=OutcomeFrameworkType.FRAMEWORK_12_PO,
                scheme=schemes['2022_scheme'],
                number=number,
                defaults={'code': f'PO{number}', 'title': title, 'description': desc},
            )
            if created:
                counts['pos_created'] += 1

        for number, title, desc in PO_11_DEFS:
            _, created = ProgramOutcome.objects.get_or_create(
                framework_type=OutcomeFrameworkType.FRAMEWORK_11_PO,
                scheme=schemes['2025_scheme'],
                number=number,
                defaults={'code': f'PO{number}', 'title': title, 'description': desc},
            )
            if created:
                counts['pos_created'] += 1
