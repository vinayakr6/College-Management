from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from apps.academics.models import (
    Course,
    CourseType,
    MOOCElectiveOption,
    ProgramCurriculumCourse,
)
from apps.accounts.models import Role, UserProfile
from apps.institution.models import (
    AcademicRegulationScheme,
    AcademicYear,
    Department,
    DepartmentType,
    Institution,
    OutcomeFrameworkType,
    Program,
    VerificationStatus,
)
from apps.nba.models import NBACycle
from apps.nba.services.sar_engine import generate_criterion_3_payload
from apps.obe.models import (
    COPOMapping,
    CourseAttainmentRun,
    CourseOutcome,
    ProgramOutcome,
    ProgramSpecificOutcome,
)

User = get_user_model()


class VTUCurriculumIntegrationTests(TestCase):
    """
    End-to-end verification of official VTU 2022 (12-PO) & 2025 (11-PO) curriculum import,
    common-course deduplication, legacy preservation, OBE/NBA isolation, and UI views.
    """

    @classmethod
    def setUpTestData(cls):
        cls.inst = Institution.objects.create(
            code='1VA',
            name='Test Engineering College',
            university_affiliation='VTU Belagavi',
            address='Bengaluru',
        )
        cls.cse_dept = Department.objects.create(
            institution=cls.inst,
            code='CSE',
            name='Computer Science & Engineering',
            department_type=DepartmentType.ENGINEERING,
        )
        cls.scheme_2022 = AcademicRegulationScheme.objects.create(
            name='VTU 2022 Scheme',
            scheme_year=2022,
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_12_PO,
            total_credits_required=160,
            verification_status=VerificationStatus.VERIFIED,
            source_document_title='VTU 2022 Official',
            issuing_authority='VTU',
        )
        cls.legacy_course = Course.objects.create(
            code='22CS52',
            title='Legacy Seed Computer Networks (Preserved)',
            department=cls.cse_dept,
            scheme=cls.scheme_2022,
            course_type=CourseType.IPCC,
            credits=4,
            total_cie_marks=50,
            total_see_marks=50,
            total_marks=100,
        )
        cls.ay = AcademicYear.objects.create(
            name='2025-2026',
            start_date='2025-08-01',
            end_date='2026-06-30',
            is_current=True,
        )
        call_command('import_vtu_curriculum', stdout=StringIO())

        cls.user = User.objects.create_user(username='hod_cse_vtu', password='pass_vtu_test_123')
        UserProfile.objects.update_or_create(
            user=cls.user,
            defaults={
                'role': Role.HOD,
                'department': cls.cse_dept,
                'is_active_in_college': True,
            },
        )

    def test_import_populates_all_six_branches_and_is_idempotent(self):
        expected_programs = {'BE-ECE', 'BE-ME', 'BE-CV', 'BE-CSE', 'BE-EEE', 'BE-CSE-AIML'}
        for prog_code in expected_programs:
            prog = Program.objects.get(code=prog_code)
            self.assertEqual(prog.semesters.count(), 8)
            self.assertTrue(
                ProgramCurriculumCourse.objects.filter(
                    program=prog, scheme__scheme_year=2022
                ).exists()
            )
            self.assertTrue(
                ProgramCurriculumCourse.objects.filter(
                    program=prog, scheme__scheme_year=2025
                ).exists()
            )

        before_courses = Course.objects.count()
        before_cos = CourseOutcome.objects.count()
        before_mappings = ProgramCurriculumCourse.objects.count()
        before_moocs = MOOCElectiveOption.objects.count()

        out = StringIO()
        call_command('import_vtu_curriculum', stdout=out)
        output_text = out.getvalue()

        self.assertIn('Courses created/upd: 0 /', output_text)
        self.assertEqual(Course.objects.count(), before_courses)
        self.assertEqual(CourseOutcome.objects.count(), before_cos)
        self.assertEqual(ProgramCurriculumCourse.objects.count(), before_mappings)
        self.assertEqual(MOOCElectiveOption.objects.count(), before_moocs)

        # Pre-existing legacy seed record must remain intact
        legacy = Course.objects.get(code='22CS52', scheme=self.scheme_2022)
        self.assertEqual(legacy.title, 'Legacy Seed Computer Networks (Preserved)')

        # Zero invented CO-PO mappings or attainment runs
        self.assertEqual(COPOMapping.objects.count(), 0)
        self.assertEqual(CourseAttainmentRun.objects.count(), 0)

    def test_common_courses_deduplicated_across_branches(self):
        scheme_25 = AcademicRegulationScheme.objects.get(scheme_year=2025)
        scheme_22 = AcademicRegulationScheme.objects.get(scheme_year=2022)

        ai_qs = Course.objects.filter(scheme=scheme_25, code='1BAIA103/203')
        self.assertEqual(ai_qs.count(), 1)
        ai_course = ai_qs.first()
        self.assertTrue(ai_course.is_common_course)
        mapped_progs = set(
            ai_course.program_mappings.values_list('program__code', flat=True)
        )
        self.assertEqual(mapped_progs, {'BE-ECE', 'BE-ME', 'BE-CV', 'BE-CSE', 'BE-EEE', 'BE-CSE-AIML'})

        cs_math_qs = Course.objects.filter(scheme=scheme_25, code='1BMATCS301')
        self.assertEqual(cs_math_qs.count(), 1)
        self.assertEqual(
            set(cs_math_qs.first().program_mappings.values_list('program__code', flat=True)),
            {'BE-CSE', 'BE-CSE-AIML'},
        )

        # Cross-scheme same/similar subject must remain isolated per scheme
        self.assertEqual(Course.objects.filter(scheme=scheme_22, code='BMATS101').count(), 1)
        self.assertEqual(Course.objects.filter(scheme=scheme_25, code='1BMATS101').count(), 1)

    def test_11po_vs_12po_and_nba_sar_criterion_3(self):
        scheme_22 = AcademicRegulationScheme.objects.get(scheme_year=2022)
        scheme_25 = AcademicRegulationScheme.objects.get(scheme_year=2025)

        self.assertEqual(scheme_25.outcome_framework, OutcomeFrameworkType.FRAMEWORK_11_PO)
        self.assertEqual(scheme_25.min_passing_cgpa, Decimal('4.00'))
        self.assertEqual(scheme_25.additional_skill_labs_required, 5)
        self.assertTrue(scheme_25.requires_ipcc_split_cie_pass)
        self.assertEqual(scheme_22.min_passing_cgpa, Decimal('5.00'))

        self.assertEqual(
            ProgramOutcome.objects.filter(scheme=scheme_25, framework_type=OutcomeFrameworkType.FRAMEWORK_11_PO).count(),
            11,
        )
        self.assertFalse(
            ProgramOutcome.objects.filter(scheme=scheme_25, number=12).exists()
        )
        self.assertEqual(
            ProgramOutcome.objects.filter(scheme=scheme_22, framework_type=OutcomeFrameworkType.FRAMEWORK_12_PO).count(),
            12,
        )

        # Reject mapping PO12 (12_PO) into a 2025 (11_PO) course CO
        course_25 = Course.objects.get(scheme=scheme_25, code='1BMATCS301')
        co_25 = course_25.course_outcomes.first()
        self.assertIsNotNone(co_25)
        po12_22 = ProgramOutcome.objects.get(scheme=scheme_22, number=12)
        bad_mapping = COPOMapping(course_outcome=co_25, program_outcome=po12_22, correlation_level=2)
        with self.assertRaises(ValidationError):
            bad_mapping.full_clean()

        # Verify NBA SAR Criterion 3 picks up common BSH courses mapped to BE-CSE without emitting PO12
        be_cse = Program.objects.get(code='BE-CSE')
        cycle = NBACycle.objects.create(
            name='CSE 2025 Test Cycle',
            program=be_cse,
            scheme=scheme_25,
            cay_academic_year=self.ay,
        )
        table_data, _warnings, traceability = generate_criterion_3_payload(cycle)
        self.assertEqual(table_data['framework'], OutcomeFrameworkType.FRAMEWORK_11_PO)
        self.assertEqual(len(table_data['po_headers']), 11)
        self.assertNotIn('PO12', table_data['po_headers'])
        sar_codes = {row['course_code'] for row in table_data['table_3_1_3']}
        self.assertIn('1BMATCS301', sar_codes)
        self.assertIn('1BAIA103/203', sar_codes)
        self.assertGreater(traceability['courses_evaluated_count'], 0)

    def test_withdrawn_course_and_scheme_only_slot_metadata(self):
        withdrawn = Course.objects.get(scheme__scheme_year=2022, code='BME657C')
        self.assertTrue(withdrawn.is_withdrawn)
        self.assertFalse(withdrawn.is_active)

        be_cse = Program.objects.get(code='BE-CSE')
        sem5_slot = ProgramCurriculumCourse.objects.get(
            program=be_cse,
            scheme__scheme_year=2025,
            semester_number=5,
            course__code='1BCS501',
        )
        self.assertFalse(sem5_slot.has_published_syllabus)

    def test_curriculum_views_and_obe_matrix_http_200(self):
        self.client.force_login(self.user)
        scheme_25 = AcademicRegulationScheme.objects.get(scheme_year=2025)
        scheme_22 = AcademicRegulationScheme.objects.get(scheme_year=2022)
        be_ece = Program.objects.get(code='BE-ECE')
        be_cse = Program.objects.get(code='BE-CSE')
        be_aiml = Program.objects.get(code='BE-CSE-AIML')

        # 1. Unpublished 2025 Sem 5-8 notice for EC
        resp = self.client.get(
            reverse('academics:curriculum_explorer'),
            {'scheme': scheme_25.pk, 'program': be_ece.pk, 'semester': 6},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Semesters V–VIII have not yet been published')

        # 2. 2022 Sem 8 with NPTEL MOOC electives
        resp = self.client.get(
            reverse('academics:curriculum_explorer'),
            {'scheme': scheme_22.pk, 'program': be_cse.pk, 'semester': 8},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'MOOC / NPTEL Online Elective Catalog')

        # 3. Course list filtered by program, semester & common courses
        resp = self.client.get(
            reverse('academics:course_list'),
            {'scheme': scheme_25.pk, 'program': be_aiml.pk, 'semester': 3, 'common': '1'},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, '1BMATCS301')

        # 4. Course detail view for shared course & withdrawn course
        math_course = Course.objects.get(scheme=scheme_25, code='1BMATCS301')
        resp = self.client.get(reverse('academics:course_detail', args=[math_course.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Branch &amp; Semester Applicability')

        wd_course = Course.objects.get(scheme=scheme_22, code='BME657C')
        resp = self.client.get(reverse('academics:course_detail', args=[wd_course.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Withdrawn Course Notice')

        # 5. Institution views
        resp = self.client.get(reverse('institution:program_list'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'BE-CSE-AIML')
        resp = self.client.get(reverse('institution:scheme_detail', args=[scheme_25.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, '4.00')
        self.assertContains(resp, 'Explore VTU Curriculum')

        # 6. Shared BSH course resolves BE-CSE-AIML PSOs when ?program=<id> passed to CO-PO matrix
        ProgramSpecificOutcome.objects.create(
            program=be_aiml,
            code='PSO1',
            title='AI & Machine Learning Systems',
            description='Apply AI/ML engineering methods.',
            order=1,
        )
        resp = self.client.get(
            reverse('obe:copo_matrix', args=[math_course.pk]),
            {'program': be_aiml.pk},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'PSO1')
        self.assertNotContains(resp, 'PO12')
