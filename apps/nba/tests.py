"""
Automated unit and integration test suite for Phase 8: NBA Accreditation,
IQAC Evidence Readiness, and SAR Reporting.
Verifies:
1. Strict 11-PO / 12-PO Framework Coexistence in SAR Reports (zero PO12 emission for 2025+)
2. Evidence Readiness calculations and status transitions
3. Missing data warnings and zero fake metrics enforcement
4. Versioned SAR Snapshots and immutability locking
5. Human peer-review sign-off workflow
6. Server-side role authorization boundaries (Super Admin, Principal, HOD, IQAC, Student)
7. CSV export generation and HTTP responses
"""

from decimal import Decimal
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError

from apps.accounts.models import Role, UserProfile
from apps.institution.models import (
    Institution, Department, Program, AcademicYear,
    AcademicRegulationScheme, OutcomeFrameworkType
)
from apps.academics.models import Course, CourseOffering
from apps.obe.models import (
    ProgramOutcome, CourseOutcome, COPOMapping,
    OBEAttainmentPolicy, CourseAttainmentRun, AttainmentRunStatus
)
from apps.nba.models import (
    NBACycle, NBACriterion, NBASubCriterion, EvidenceReadinessItem,
    ReadinessStatus, SARDraftSnapshot, SARPeerReview, ReviewAction,
    SARSnapshotStatus, SARCriterionType, AccreditationTier, CycleStatus
)
from apps.nba.services.sar_engine import generate_criterion_3_payload
from apps.nba.services.readiness_engine import compute_cycle_readiness


class NBAAccreditationSARTestSuite(TestCase):
    def setUp(self):
        # 1. Base Institution & Department
        self.inst = Institution.objects.create(name="VTU Engineering College", code="1VA")
        self.dept = Department.objects.create(institution=self.inst, name="Computer Science & Engineering", code="CSE")
        self.program = Program.objects.create(department=self.dept, name="B.E. Computer Science & Engineering", code="BE-CSE")

        # 2. Academic Years
        self.cay = AcademicYear.objects.create(name="2024-2025", start_date="2024-08-01", end_date="2025-07-31", is_current=True)
        self.caym1 = AcademicYear.objects.create(name="2023-2024", start_date="2023-08-01", end_date="2024-07-31")
        self.caym2 = AcademicYear.objects.create(name="2022-2023", start_date="2022-08-01", end_date="2023-07-31")

        # 3. Schemes: Pre-2025 (12-PO) & 2025 Onwards (11-PO)
        self.scheme_2022 = AcademicRegulationScheme.objects.create(
            name="VTU 2022 Scheme",
            scheme_year=2022,
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_12_PO,
            issuing_authority="VTU Belagavi",
            source_document_title="VTU 2022 Scheme Regulation Manual",
            verification_status="VERIFIED"
        )
        self.scheme_2025 = AcademicRegulationScheme.objects.create(
            name="VTU 2025 Scheme",
            scheme_year=2025,
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_11_PO,
            issuing_authority="VTU Belagavi",
            source_document_title="VTU 2025 Scheme NEP/AICTE Guidelines",
            verification_status="VERIFIED"
        )

        # 4. Program Outcomes for 12-PO Framework (PO1 to PO12)
        for i in range(1, 13):
            ProgramOutcome.objects.create(
                framework_type=OutcomeFrameworkType.FRAMEWORK_12_PO,
                scheme=self.scheme_2022,
                code=f"PO{i}",
                number=i,
                title=f"Program Outcome {i} (12-PO)",
                description=f"Description for PO{i}"
            )

        # Program Outcomes for 11-PO Framework (PO1 to PO11 only)
        for i in range(1, 12):
            ProgramOutcome.objects.create(
                framework_type=OutcomeFrameworkType.FRAMEWORK_11_PO,
                scheme=self.scheme_2025,
                code=f"PO{i}",
                number=i,
                title=f"Program Outcome {i} (11-PO)",
                description=f"Description for PO{i}"
            )

        # 5. NBA Criteria & Sub-criteria
        self.c3 = NBACriterion.objects.create(
            criterion_number=3,
            tier=AccreditationTier.TIER_2,
            title="Course Outcomes and Program Outcomes",
            max_marks=120,
            description="CO-PO mapping and attainment evaluation"
        )
        self.sc31 = NBASubCriterion.objects.create(criterion=self.c3, code="3.1", title="Correlation", max_marks=Decimal('20.00'))
        self.sc32 = NBASubCriterion.objects.create(criterion=self.c3, code="3.2", title="CO Attainment", max_marks=Decimal('50.00'))
        self.sc33 = NBASubCriterion.objects.create(criterion=self.c3, code="3.3", title="PO Attainment", max_marks=Decimal('50.00'))

        # 6. Users with distinct roles
        self.admin = User.objects.create_user(username='admin_usr', password='Password@123')
        self.admin.profile.role = Role.SUPER_ADMIN
        self.admin.profile.save()

        self.hod = User.objects.create_user(username='hod_usr', password='Password@123')
        self.hod.profile.role = Role.HOD
        self.hod.profile.save()

        self.iqac = User.objects.create_user(username='iqac_usr', password='Password@123')
        self.iqac.profile.role = Role.IQAC_NBA
        self.iqac.profile.save()

        self.faculty = User.objects.create_user(username='fac_usr', password='Password@123')
        self.faculty.profile.role = Role.FACULTY
        self.faculty.profile.save()

        self.student = User.objects.create_user(username='stu_usr', password='Password@123')
        self.student.profile.role = Role.STUDENT
        self.student.profile.save()

        # 7. Cycles
        self.cycle_12po = NBACycle.objects.create(
            name="CSE NBA Cycle 2022 (12-PO)",
            program=self.program,
            tier=AccreditationTier.TIER_2,
            scheme=self.scheme_2022,
            cay_academic_year=self.cay,
            cay_minus_1=self.caym1,
            cay_minus_2=self.caym2,
            coordinator=self.iqac,
            status=CycleStatus.DATA_COLLECTION
        )
        self.cycle_11po = NBACycle.objects.create(
            name="CSE NBA Cycle 2025 (11-PO)",
            program=self.program,
            tier=AccreditationTier.TIER_2,
            scheme=self.scheme_2025,
            cay_academic_year=self.cay,
            cay_minus_1=self.caym1,
            cay_minus_2=self.caym2,
            coordinator=self.iqac,
            status=CycleStatus.PLANNING
        )

        # 8. Courses
        self.course_12 = Course.objects.create(
            code="22CS51",
            title="Software Engineering",
            department=self.dept,
            scheme=self.scheme_2022,
            credits=3,
            total_cie_marks=50,
            total_see_marks=50,
            total_marks=100
        )
        self.co1 = CourseOutcome.objects.create(
            course=self.course_12,
            code="CO1",
            number=1,
            statement="Understand SDLC models",
            bloom_level="L2",
            target_percentage=Decimal('60.00'),
            target_level=Decimal('2.50')
        )
        # Map CO1 to PO12 (valid for 12-PO)
        po12 = ProgramOutcome.objects.get(framework_type=OutcomeFrameworkType.FRAMEWORK_12_PO, number=12)
        COPOMapping.objects.create(
            course_outcome=self.co1,
            program_outcome=po12,
            correlation_level=3,
            justification="Lifelong engineering learning"
        )

        self.course_11 = Course.objects.create(
            code="25CS101",
            title="Introduction to AI & Programming",
            department=self.dept,
            scheme=self.scheme_2025,
            credits=4,
            total_cie_marks=50,
            total_see_marks=50,
            total_marks=100
        )
        self.co1_11 = CourseOutcome.objects.create(
            course=self.course_11,
            code="CO1",
            number=1,
            statement="Formulate algorithmic problem solutions",
            bloom_level="L3",
            target_percentage=Decimal('60.00'),
            target_level=Decimal('2.50')
        )
        po1_11 = ProgramOutcome.objects.get(framework_type=OutcomeFrameworkType.FRAMEWORK_11_PO, number=1)
        COPOMapping.objects.create(
            course_outcome=self.co1_11,
            program_outcome=po1_11,
            correlation_level=3,
            justification="Engineering problem solving foundation"
        )

    # ----------------------------------------------------
    # 1. 11-PO / 12-PO Framework Coexistence Tests
    # ----------------------------------------------------
    def test_sar_engine_12_po_framework_emits_12_pos(self):
        table_data, warnings, traceability = generate_criterion_3_payload(self.cycle_12po)
        self.assertFalse(table_data['is_11_po'])
        self.assertEqual(table_data['po_count'], 12)
        self.assertIn('PO12', table_data['po_headers'])
        self.assertIn('PO12', table_data['all_headers'])

        # Verify Table 3.1.3 contains PO12 mapping
        row = table_data['table_3_1_3'][0]
        self.assertEqual(row['course_code'], '22CS51')
        self.assertEqual(row['mappings']['PO12'], 3.0)

    def test_sar_engine_11_po_framework_strictly_forbids_po12(self):
        table_data, warnings, traceability = generate_criterion_3_payload(self.cycle_11po)
        self.assertTrue(table_data['is_11_po'])
        self.assertEqual(table_data['po_count'], 11)
        self.assertEqual(len(table_data['po_headers']), 11)
        self.assertNotIn('PO12', table_data['po_headers'])
        self.assertNotIn('PO12', table_data['all_headers'])

        # Table 3.1.3 must not have PO12 key
        row = table_data['table_3_1_3'][0]
        self.assertEqual(row['course_code'], '25CS101')
        self.assertNotIn('PO12', row['mappings'])

    # ----------------------------------------------------
    # 2. Evidence Readiness Calculations Tests
    # ----------------------------------------------------
    def test_compute_cycle_readiness_metrics(self):
        item1 = EvidenceReadinessItem.objects.create(
            cycle=self.cycle_12po,
            sub_criterion=self.sc31,
            title="Item 1",
            status=ReadinessStatus.VERIFIED,
            readiness_score=100
        )
        item2 = EvidenceReadinessItem.objects.create(
            cycle=self.cycle_12po,
            sub_criterion=self.sc32,
            title="Item 2",
            status=ReadinessStatus.MISSING,
            readiness_score=0
        )
        overall_stats, criteria_breakdown = compute_cycle_readiness(self.cycle_12po)
        self.assertEqual(overall_stats['total_items'], 2)
        self.assertEqual(overall_stats['verified_items'], 1)
        self.assertEqual(overall_stats['missing_items'], 1)
        self.assertEqual(overall_stats['overall_pct'], 50.0)

        # Transition item2 to VERIFIED -> recalculate
        item2.status = ReadinessStatus.VERIFIED
        item2.readiness_score = 100
        item2.save()

        overall_stats_updated, _ = compute_cycle_readiness(self.cycle_12po)
        self.assertEqual(overall_stats_updated['verified_items'], 2)
        self.assertEqual(overall_stats_updated['overall_pct'], 100.0)

    # ----------------------------------------------------
    # 3. Missing Data Diagnostics & Zero Fake Metrics
    # ----------------------------------------------------
    def test_missing_data_warnings_generation(self):
        # Create course with 0 COs
        Course.objects.create(
            code="22CS52",
            title="Computer Networks",
            department=self.dept,
            scheme=self.scheme_2022,
            credits=3,
            total_cie_marks=50,
            total_see_marks=50,
            total_marks=100
        )
        table_data, warnings, traceability = generate_criterion_3_payload(self.cycle_12po)
        warning_codes = [w['code'] for w in warnings]
        self.assertIn('MISSING_COS', warning_codes)

        # Verify no fabricated values for the unconfigured course
        courses_in_table = [r['course_code'] for r in table_data['table_3_1_1']]
        self.assertNotIn('22CS52', courses_in_table)

    # ----------------------------------------------------
    # 4. Versioned SAR Snapshots & Immutability Locking
    # ----------------------------------------------------
    def test_sar_snapshot_freezing_and_immutability(self):
        snapshot = SARDraftSnapshot.objects.create(
            cycle=self.cycle_12po,
            criterion_type=SARCriterionType.CRITERION_3,
            title="SAR Criterion 3 Test Snapshot",
            version=1,
            status=SARSnapshotStatus.DRAFT,
            is_locked=False,
            table_data={"data": "initial"},
            created_by=self.admin
        )
        self.assertFalse(snapshot.is_locked)

        # Freeze the snapshot
        snapshot.freeze(self.admin)
        self.assertTrue(snapshot.is_locked)
        self.assertEqual(snapshot.status, SARSnapshotStatus.FROZEN_LOCKED)

        # Attempt to mutate locked data -> should raise ValidationError
        snapshot.table_data = {"data": "tampered"}
        with self.assertRaises(ValidationError):
            snapshot.clean()

    # ----------------------------------------------------
    # 5. Human Peer-Review Sign-off Workflow
    # ----------------------------------------------------
    def test_peer_review_endorsement_and_freeze(self):
        snapshot = SARDraftSnapshot.objects.create(
            cycle=self.cycle_12po,
            criterion_type=SARCriterionType.CRITERION_3,
            title="SAR Review Test Snapshot",
            version=1,
            status=SARSnapshotStatus.DRAFT,
            is_locked=False,
            created_by=self.admin
        )
        client = Client()
        client.force_login(self.hod)

        # HOD Endorses
        review_url = reverse('nba:sar_review', kwargs={'pk': snapshot.pk})
        resp = client.post(review_url, {
            'action': ReviewAction.ENDORSE,
            'comments': "HOD reviewed: CO-PO matrices verified against syllabus."
        })
        self.assertEqual(resp.status_code, 302)
        snapshot.refresh_from_db()
        self.assertEqual(snapshot.status, SARSnapshotStatus.HOD_APPROVED)
        self.assertEqual(snapshot.peer_reviews.count(), 1)

        # Principal Freezes
        client.force_login(self.admin)
        resp2 = client.post(review_url, {
            'action': ReviewAction.FREEZE,
            'comments': "Principal verified and locked for NBA submission."
        })
        self.assertEqual(resp2.status_code, 302)
        snapshot.refresh_from_db()
        self.assertEqual(snapshot.status, SARSnapshotStatus.FROZEN_LOCKED)
        self.assertTrue(snapshot.is_locked)

    # ----------------------------------------------------
    # 6. Server-Side Authorization Boundaries
    # ----------------------------------------------------
    def test_authorization_role_boundaries(self):
        client = Client()

        # Anonymous user redirected to login
        dashboard_url = reverse('nba:dashboard')
        resp = client.get(dashboard_url)
        self.assertEqual(resp.status_code, 302)

        # Student user blocked from cycle creation
        client.force_login(self.student)
        cycle_add_url = reverse('nba:cycle_add')
        resp_student = client.get(cycle_add_url)
        self.assertEqual(resp_student.status_code, 403)

        # IQAC coordinator allowed
        client.force_login(self.iqac)
        resp_iqac = client.get(cycle_add_url)
        self.assertEqual(resp_iqac.status_code, 200)

    # ----------------------------------------------------
    # 7. CSV Export Verification
    # ----------------------------------------------------
    def test_csv_export_endpoints(self):
        table_data, warnings, traceability = generate_criterion_3_payload(self.cycle_12po)
        snapshot = SARDraftSnapshot.objects.create(
            cycle=self.cycle_12po,
            criterion_type=SARCriterionType.CRITERION_3,
            title="CSV Export Test",
            version=1,
            table_data=table_data,
            missing_data_warnings=warnings,
            created_by=self.admin
        )
        client = Client()
        client.force_login(self.admin)

        tables = ['table_3_1_3', 'table_3_2_2', 'table_3_3_2', 'warnings']
        for tbl in tables:
            url = reverse('nba:sar_export_csv', kwargs={'pk': snapshot.pk, 'table_name': tbl})
            resp = client.get(url)
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp['Content-Type'], 'text/csv')
            self.assertTrue(len(resp.content) > 0)
