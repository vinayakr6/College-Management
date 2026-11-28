"""
Automated tests for Phase 9 Module 2: Research, Grants, Patents & Student Projects.
Verifies domain rules, 11-PO vs 12-PO project validation, role/record authorization,
NBA evidence promotion, and CSV exports.
"""

from datetime import date
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse

from apps.accounts.models import Role
from apps.institution.models import (
    AcademicRegulationScheme, AcademicYear, Cohort, Department, Institution,
    OutcomeFrameworkType, Program
)
from apps.obe.models import NBAEvidenceRecord
from apps.students.models import StudentProfile
from apps.research.models import (
    EngagementType, GrantStatus, PatentRecord, PatentStatus, ProjectCategory,
    ProjectStatus, PublicationStatus, PublicationType,
    ResearchGrantConsultancy, ResearchPublication, StudentProject,
    StudentProjectMember
)


class ResearchModuleTestSuite(TestCase):
    def setUp(self):
        self.inst = Institution.objects.create(name="VTU Engineering College", code="1VA")
        self.dept = Department.objects.create(institution=self.inst, name="CSE", code="CSE")
        self.program = Program.objects.create(department=self.dept, name="B.E. CSE", code="BE-CSE")
        self.ay = AcademicYear.objects.create(
            name="2024-2025", start_date="2024-08-01", end_date="2025-07-31", is_current=True
        )
        self.scheme_2022 = AcademicRegulationScheme.objects.create(
            name="VTU 2022 Scheme",
            scheme_year=2022,
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_12_PO,
            issuing_authority="VTU Belagavi",
            source_document_title="VTU 2022 Regulations",
            verification_status="VERIFIED"
        )
        self.scheme_2025 = AcademicRegulationScheme.objects.create(
            name="VTU 2025 Scheme",
            scheme_year=2025,
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_11_PO,
            issuing_authority="VTU Belagavi",
            source_document_title="VTU 2025 Regulations",
            verification_status="VERIFIED"
        )
        self.cohort_2022 = Cohort.objects.create(
            program=self.program,
            name="2022-2026 CSE",
            expected_graduation_year=2026,
            regulation_scheme=self.scheme_2022,
            admission_academic_year=self.ay
        )

        # Users
        self.hod = User.objects.create_user(username='hod_res', password='Password@123')
        self.hod.profile.role = Role.HOD
        self.hod.profile.save()

        self.faculty1 = User.objects.create_user(username='fac1_res', password='Password@123')
        self.faculty1.profile.role = Role.FACULTY
        self.faculty1.profile.save()

        self.faculty2 = User.objects.create_user(username='fac2_res', password='Password@123')
        self.faculty2.profile.role = Role.FACULTY
        self.faculty2.profile.save()

        self.student_user = User.objects.create_user(username='stu_res', password='Password@123')
        self.student_user.profile.role = Role.STUDENT
        self.student_user.profile.save()
        self.student_profile = StudentProfile.objects.create(
            user=self.student_user,
            usn="1VA22CS001",
            program=self.program,
            cohort=self.cohort_2022,
            admission_date=date(2022, 9, 1)
        )

        # Domain fixtures
        self.pub = ResearchPublication.objects.create(
            title="Edge AI Telemetry Paper",
            publication_type=PublicationType.JOURNAL_SCOPUS,
            journal_or_conference_name="Sensors Journal",
            issn_isbn="1424-8220",
            doi_or_url="10.3390/s24010011",
            academic_year=self.ay,
            department=self.dept,
            lead_author=self.faculty1,
            publication_date=date(2024, 10, 1),
            status=PublicationStatus.PUBLISHED
        )
        self.grant = ResearchGrantConsultancy.objects.create(
            project_code="DST-001",
            title="TinyML Healthcare",
            engagement_type=EngagementType.SPONSORED_GRANT,
            funding_agency="DST India",
            academic_year=self.ay,
            department=self.dept,
            principal_investigator=self.faculty1,
            sanctioned_amount_inr=Decimal('500000.00'),
            amount_received_inr=Decimal('250000.00'),
            start_date=date(2024, 6, 1),
            status=GrantStatus.ONGOING
        )
        self.project = StudentProject.objects.create(
            project_code="PRJ-22-01",
            title="Autonomous Wheelchair",
            category=ProjectCategory.MAJOR_CAPSTONE,
            academic_year=self.ay,
            program=self.program,
            scheme=self.scheme_2022,
            guide=self.faculty1,
            domain_area="Robotics",
            abstract="SLAM wheelchair navigation.",
            target_po_codes="PO1, PO3, PO12",
            status=ProjectStatus.IN_PROGRESS
        )
        StudentProjectMember.objects.create(
            project=self.project, student=self.student_profile, role_in_team="Lead"
        )

    # --------------------------------------------------------
    # 1. Domain Validation & 11-PO / 12-PO Scheme Coexistence
    # --------------------------------------------------------
    def test_student_project_11_po_strictly_rejects_po12(self):
        # 2022 Scheme allows PO12
        self.project.full_clean()

        # 2025 Scheme (11-PO) must reject PO12
        proj_11 = StudentProject(
            project_code="PRJ-25-01",
            title="2025 AI Tutor",
            category=ProjectCategory.MINI_PROJECT,
            academic_year=self.ay,
            program=self.program,
            scheme=self.scheme_2025,
            guide=self.faculty1,
            domain_area="NLP",
            abstract="Tutor chatbot.",
            target_po_codes="PO1, PO5, PO12"
        )
        with self.assertRaises(ValidationError) as ctx:
            proj_11.full_clean()
        self.assertIn('target_po_codes', ctx.exception.message_dict)

        # Valid 11-PO project passes cleanly
        proj_11.target_po_codes = "PO1, PO5, PO11"
        proj_11.full_clean()

    def test_grant_and_patent_and_publication_validation_rules(self):
        bad_grant = ResearchGrantConsultancy(
            project_code="BAD-01",
            title="Bad Grant",
            funding_agency="Agency",
            academic_year=self.ay,
            department=self.dept,
            principal_investigator=self.faculty1,
            sanctioned_amount_inr=Decimal('100000.00'),
            amount_received_inr=Decimal('150000.00'),
            start_date=date(2024, 5, 1)
        )
        with self.assertRaises(ValidationError):
            bad_grant.full_clean()

        bad_pub = ResearchPublication(
            title="Unverified Missing DOI",
            journal_or_conference_name="Conf",
            academic_year=self.ay,
            department=self.dept,
            lead_author=self.faculty1,
            status=PublicationStatus.VERIFIED
        )
        with self.assertRaises(ValidationError):
            bad_pub.full_clean()

        bad_patent = PatentRecord(
            application_number="PAT-ERR-1",
            title="Bad Patent",
            academic_year=self.ay,
            department=self.dept,
            lead_inventor=self.faculty1,
            inventors_list="Faculty 1",
            filing_date=date(2024, 8, 1),
            status=PatentStatus.GRANTED,
            grant_date=None
        )
        with self.assertRaises(ValidationError):
            bad_patent.full_clean()

    # --------------------------------------------------------
    # 2. Server-Side Permissions & Record-Level Access Checks
    # --------------------------------------------------------
    def test_role_and_record_level_authorization(self):
        client = Client()

        # Anonymous redirected
        self.assertEqual(client.get(reverse('research:dashboard')).status_code, 302)

        # Student blocked from faculty R&D dashboard, publications & grants; allowed student projects list
        client.force_login(self.student_user)
        self.assertEqual(client.get(reverse('research:dashboard')).status_code, 403)
        self.assertEqual(client.get(reverse('research:publication_list')).status_code, 403)
        self.assertEqual(client.get(reverse('research:grant_list')).status_code, 403)
        self.assertEqual(client.get(reverse('research:project_list')).status_code, 200)

        # Student CANNOT evaluate their own project (403)
        resp_eval = client.post(
            reverse('research:project_evaluate', kwargs={'pk': self.project.pk}),
            {'status': ProjectStatus.EVALUATED, 'evaluation_score': '100.00'}
        )
        self.assertEqual(resp_eval.status_code, 403)

        # Student team member CAN edit their active project pre-evaluation
        self.assertEqual(
            client.get(reverse('research:project_edit', kwargs={'pk': self.project.pk})).status_code,
            200
        )

        # Record-level check: Unrelated faculty2 cannot edit faculty1's publication or grant
        client.force_login(self.faculty2)
        self.assertEqual(
            client.get(reverse('research:publication_edit', kwargs={'pk': self.pub.pk})).status_code,
            403
        )
        self.assertEqual(
            client.get(reverse('research:grant_edit', kwargs={'pk': self.grant.pk})).status_code,
            403
        )
        # Faculty1 cannot verify their own publication (only HOD/IQAC/Principal)
        client.force_login(self.faculty1)
        self.assertEqual(
            client.post(reverse('research:publication_verify', kwargs={'pk': self.pub.pk})).status_code,
            403
        )

    # --------------------------------------------------------
    # 3. Verification, Evaluation, NBA Evidence & CSV Exports
    # --------------------------------------------------------
    def test_verification_evaluation_nba_linkage_and_csv_exports(self):
        client = Client()
        client.force_login(self.hod)

        # HOD verifies publication & promotes to NBA Evidence Vault
        resp_ver = client.post(reverse('research:publication_verify', kwargs={'pk': self.pub.pk}))
        self.assertEqual(resp_ver.status_code, 302)
        self.pub.refresh_from_db()
        self.assertEqual(self.pub.status, PublicationStatus.VERIFIED)

        client.post(reverse('research:link_nba_evidence', kwargs={'source_type': 'publication', 'pk': self.pub.pk}))
        self.pub.refresh_from_db()
        self.assertIsNotNone(self.pub.linked_evidence)

        # Evaluate student project & link to Criterion 3 NBA Evidence
        client.post(
            reverse('research:project_evaluate', kwargs={'pk': self.project.pk}),
            {'status': ProjectStatus.EVALUATED, 'evaluation_score': '88.50', 'evaluation_remarks': 'Solid demo.'}
        )
        self.project.refresh_from_db()
        self.assertEqual(self.project.status, ProjectStatus.EVALUATED)
        self.assertEqual(self.project.evaluation_score, Decimal('88.50'))

        client.post(reverse('research:link_nba_evidence', kwargs={'source_type': 'project', 'pk': self.project.pk}))
        self.project.refresh_from_db()
        self.assertIsNotNone(self.project.linked_evidence)
        self.assertEqual(NBAEvidenceRecord.objects.count(), 2)

        # CSV Exports
        for url_name in ['research:publication_export_csv', 'research:grant_export_csv', 'research:project_export_csv']:
            resp = client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp['Content-Type'], 'text/csv')
            self.assertTrue(len(resp.content) > 20)
