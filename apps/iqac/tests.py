"""
Comprehensive automated tests for Phase 9 Module 1:
IQAC, Institutional Committees, Meetings, Events/FDPs, Quality Initiatives & Annual Reports.
Verifies business rules, immutability, evidence linkage, CSV exports, and role/record permissions.
"""

from datetime import date, timedelta
from django.core.exceptions import ValidationError
from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse

from apps.accounts.models import Role
from apps.institution.models import (
    AcademicRegulationScheme, AcademicYear, Department, Institution,
    OutcomeFrameworkType, Program
)
from apps.obe.models import NBAEvidenceRecord
from apps.iqac.models import (
    AcademicEvent, ActionItemStatus, AnnualReportStatus, Committee,
    CommitteeMeeting, CommitteeMember, CommitteeRole, CommitteeType,
    EventCategory, EventParticipation, EventStatus, IQACAnnualReport,
    InitiativeCategory, InitiativeStatus, MeetingActionItem, MeetingStatus,
    ParticipantRole, ParticipantType, QualityInitiative
)
from apps.iqac.services.report_engine import compile_annual_report_summary


class IQACModuleTestSuite(TestCase):
    def setUp(self):
        self.inst = Institution.objects.create(name="VTU Engineering College", code="1VA")
        self.dept = Department.objects.create(institution=self.inst, name="Computer Science & Engineering", code="CSE")
        self.program = Program.objects.create(department=self.dept, name="B.E. CSE", code="BE-CSE")
        self.ay = AcademicYear.objects.create(
            name="2024-2025", start_date="2024-08-01", end_date="2025-07-31", is_current=True
        )
        self.scheme = AcademicRegulationScheme.objects.create(
            name="VTU 2022 Scheme",
            scheme_year=2022,
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_12_PO,
            issuing_authority="VTU Belagavi",
            source_document_title="VTU 2022 Regulations",
            verification_status="VERIFIED"
        )

        # Users across distinct roles
        self.iqac = User.objects.create_user(username='iqac_u', password='Password@123')
        self.iqac.profile.role = Role.IQAC_NBA
        self.iqac.profile.save()

        self.hod = User.objects.create_user(username='hod_u', password='Password@123')
        self.hod.profile.role = Role.HOD
        self.hod.profile.save()

        self.faculty1 = User.objects.create_user(username='fac1_u', password='Password@123')
        self.faculty1.profile.role = Role.FACULTY
        self.faculty1.profile.save()

        self.faculty2 = User.objects.create_user(username='fac2_u', password='Password@123')
        self.faculty2.profile.role = Role.FACULTY
        self.faculty2.profile.save()

        self.student = User.objects.create_user(username='stu_u', password='Password@123')
        self.student.profile.role = Role.STUDENT
        self.student.profile.save()

        # Committee & Meeting
        self.committee = Committee.objects.create(
            code="IQAC-TEST",
            name="Central IQAC",
            committee_type=CommitteeType.IQAC,
            academic_year=self.ay,
            chairperson=self.hod,
            convener=self.iqac
        )
        self.meeting = CommitteeMeeting.objects.create(
            committee=self.committee,
            meeting_number="IQAC-M01",
            title="Semester Quality Audit",
            meeting_date=date(2024, 10, 15),
            agenda="Review syllabus coverage and CIE quality.",
            minutes_of_meeting="All departments submitted CO-PO mappings.",
            resolutions="Approved audit report.",
            status=MeetingStatus.MINUTES_DRAFT,
            recorded_by=self.iqac
        )
        self.action_item = MeetingActionItem.objects.create(
            meeting=self.meeting,
            description="Submit lab safety compliance sheet.",
            assigned_to=self.faculty1,
            target_date=date.today() + timedelta(days=7),
            status=ActionItemStatus.OPEN
        )

        self.event = AcademicEvent.objects.create(
            title="OBE & NBA FDP",
            category=EventCategory.FDP,
            academic_year=self.ay,
            organizing_department=self.dept,
            organizing_committee=self.committee,
            coordinator=self.faculty1,
            start_date=date(2024, 11, 1),
            end_date=date(2024, 11, 5),
            objectives="Train faculty on attainment calculations.",
            outcomes_summary="25 faculty trained.",
            status=EventStatus.COMPLETED
        )
        EventParticipation.objects.create(
            event=self.event,
            user=self.faculty1,
            participant_name="Faculty One",
            participant_type=ParticipantType.FACULTY,
            role=ParticipantRole.PARTICIPANT,
            attended=True,
            certificate_issued=True,
            feedback_rating=5
        )

    # --------------------------------------------------------
    # 1. Domain Validation Rules
    # --------------------------------------------------------
    def test_committee_member_requires_user_or_external_name(self):
        invalid_member = CommitteeMember(committee=self.committee, role_in_committee=CommitteeRole.EXTERNAL_EXPERT)
        with self.assertRaises(ValidationError):
            invalid_member.full_clean()

        ext_member = CommitteeMember(
            committee=self.committee,
            external_name="Dr. External",
            role_in_committee=CommitteeRole.EXTERNAL_EXPERT
        )
        ext_member.full_clean()
        ext_member.save()
        self.assertEqual(ext_member.display_name, "Dr. External")

    def test_action_item_completion_requires_notes_and_event_dates(self):
        self.action_item.status = ActionItemStatus.COMPLETED
        self.action_item.completion_notes = ""
        with self.assertRaises(ValidationError):
            self.action_item.full_clean()

        bad_event = AcademicEvent(
            title="Bad Dates",
            category=EventCategory.WORKSHOP,
            academic_year=self.ay,
            coordinator=self.faculty1,
            start_date=date(2024, 11, 10),
            end_date=date(2024, 11, 8),
            objectives="Test"
        )
        with self.assertRaises(ValidationError):
            bad_event.full_clean()

    def test_quality_initiative_requires_impact_evidence_before_implemented(self):
        qi = QualityInitiative(
            title="Paper Moderation",
            academic_year=self.ay,
            category=InitiativeCategory.ASSESSMENT,
            problem_statement="Uneven Bloom levels",
            action_plan="Peer review checklist",
            lead_owner=self.faculty1,
            status=InitiativeStatus.IMPLEMENTED,
            impact_evidence=""
        )
        with self.assertRaises(ValidationError):
            qi.full_clean()

    def test_annual_report_immutability_once_locked(self):
        summary = compile_annual_report_summary(self.ay)
        report = IQACAnnualReport.objects.create(
            title="AQAR 2024-2025",
            academic_year=self.ay,
            version=1,
            compiled_summary=summary,
            created_by=self.iqac
        )
        report.freeze(self.iqac)
        self.assertTrue(report.is_locked)
        self.assertEqual(report.status, AnnualReportStatus.APPROVED)

        report.executive_narrative = "Unauthorized tamper"
        with self.assertRaises(ValidationError):
            report.clean()

    # --------------------------------------------------------
    # 2. Server-Side Permissions & Record-Level Access Checks
    # --------------------------------------------------------
    def test_role_and_record_level_authorization(self):
        client = Client()

        # Anonymous redirected
        resp = client.get(reverse('iqac:dashboard'))
        self.assertEqual(resp.status_code, 302)

        # Student blocked from internal IQAC governance views, but can browse events list
        client.force_login(self.student)
        self.assertEqual(client.get(reverse('iqac:dashboard')).status_code, 403)
        self.assertEqual(client.get(reverse('iqac:committee_list')).status_code, 403)
        self.assertEqual(client.get(reverse('iqac:meeting_list')).status_code, 403)
        self.assertEqual(client.get(reverse('iqac:report_list')).status_code, 403)
        self.assertEqual(client.get(reverse('iqac:event_list')).status_code, 200)

        # Faculty blocked from creating committees or generating annual reports
        client.force_login(self.faculty2)
        self.assertEqual(client.get(reverse('iqac:committee_add')).status_code, 403)
        self.assertEqual(client.post(reverse('iqac:report_generate'), {'academic_year': self.ay.pk}).status_code, 403)

        # Record-level check: Unrelated faculty2 cannot update faculty1's action item (403)
        resp_unauth_action = client.post(
            reverse('iqac:action_update', kwargs={'pk': self.action_item.pk}),
            {'status': ActionItemStatus.IN_PROGRESS, 'completion_notes': 'Trying'}
        )
        self.assertEqual(resp_unauth_action.status_code, 403)

        # Assignee faculty1 CAN update their own assigned action item
        client.force_login(self.faculty1)
        resp_auth_action = client.post(
            reverse('iqac:action_update', kwargs={'pk': self.action_item.pk}),
            {'status': ActionItemStatus.COMPLETED, 'completion_notes': 'Safety checklist filed in Lab 2.'}
        )
        self.assertEqual(resp_auth_action.status_code, 302)
        self.action_item.refresh_from_db()
        self.assertEqual(self.action_item.status, ActionItemStatus.COMPLETED)

    # --------------------------------------------------------
    # 3. End-to-End Workflows, NBA Evidence Bridge & Exports
    # --------------------------------------------------------
    def test_meeting_approval_nba_evidence_linkage_and_csv_exports(self):
        client = Client()
        client.force_login(self.iqac)

        # Approve meeting minutes
        resp_approve = client.post(reverse('iqac:meeting_approve', kwargs={'pk': self.meeting.pk}))
        self.assertEqual(resp_approve.status_code, 302)
        self.meeting.refresh_from_db()
        self.assertEqual(self.meeting.status, MeetingStatus.APPROVED)

        # Approved meeting minutes cannot be edited
        resp_edit = client.get(reverse('iqac:meeting_edit', kwargs={'pk': self.meeting.pk}))
        self.assertEqual(resp_edit.status_code, 302)

        # Promote approved meeting directly into NBA Evidence Vault
        resp_link = client.post(
            reverse('iqac:link_nba_evidence', kwargs={'source_type': 'meeting', 'pk': self.meeting.pk})
        )
        self.assertEqual(resp_link.status_code, 302)
        self.meeting.refresh_from_db()
        self.assertIsNotNone(self.meeting.linked_evidence)
        self.assertEqual(NBAEvidenceRecord.objects.count(), 1)

        # Approve Event Report & Export Participants CSV
        client.post(reverse('iqac:event_approve', kwargs={'pk': self.event.pk}))
        self.event.refresh_from_db()
        self.assertEqual(self.event.status, EventStatus.REPORT_APPROVED)

        resp_ev_csv = client.get(reverse('iqac:event_export_csv', kwargs={'pk': self.event.pk}))
        self.assertEqual(resp_ev_csv.status_code, 200)
        self.assertEqual(resp_ev_csv['Content-Type'], 'text/csv')
        self.assertIn(b'Faculty One', resp_ev_csv.content)

        # Compile Annual Report & Export CSV
        resp_gen = client.post(
            reverse('iqac:report_generate'),
            {'academic_year': self.ay.pk, 'executive_narrative': 'Compiled test report.'}
        )
        self.assertEqual(resp_gen.status_code, 302)
        report = IQACAnnualReport.objects.first()
        self.assertEqual(report.compiled_summary['meetings_approved'], 1)
        self.assertEqual(report.compiled_summary['participants_total'], 1)

        resp_rep_csv = client.get(reverse('iqac:report_export_csv', kwargs={'pk': report.pk}))
        self.assertEqual(resp_rep_csv.status_code, 200)
        self.assertEqual(resp_rep_csv['Content-Type'], 'text/csv')
        self.assertIn(b'Meetings Approved,1', resp_rep_csv.content)
