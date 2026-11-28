"""
Management command to seed synthetic IQAC, Committees, Meetings,
Academic Events/FDPs, Quality Initiatives, and Annual Report data.
"""

from datetime import timedelta
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone

from apps.accounts.models import Role
from apps.institution.models import AcademicYear, Department
from apps.iqac.models import (
    AcademicEvent, ActionItemStatus, AnnualReportStatus, Committee,
    CommitteeMeeting, CommitteeMember, CommitteeRole, CommitteeType,
    EventCategory, EventParticipation, EventStatus, IQACAnnualReport,
    InitiativeCategory, InitiativeStatus, MeetingActionItem, MeetingStatus,
    ParticipantRole, ParticipantType, QualityInitiative
)
from apps.iqac.services.report_engine import compile_annual_report_summary


class Command(BaseCommand):
    help = "Seeds synthetic IQAC committees, meetings, action items, FDPs/events, quality initiatives, and annual reports"

    def handle(self, *args, **options):
        self.stdout.write("Starting Phase 9 (IQAC, Committees & Events) data seeding...")

        admin_user, _ = User.objects.get_or_create(username='admin', defaults={'is_staff': True, 'is_superuser': True})
        principal, _ = User.objects.get_or_create(username='principal', defaults={'first_name': 'Dr. Ananth', 'last_name': 'Rao'})
        hod_cse, _ = User.objects.get_or_create(username='hod_cse', defaults={'first_name': 'Dr. Meera', 'last_name': 'Kulkarni'})
        iqac_coord, _ = User.objects.get_or_create(username='iqac_coord', defaults={'first_name': 'Dr. Ramesh', 'last_name': 'Babu'})
        faculty_vr, _ = User.objects.get_or_create(username='faculty_vr', defaults={'first_name': 'Prof. Vikram', 'last_name': 'Reddy'})

        for u, r in [(principal, Role.PRINCIPAL), (hod_cse, Role.HOD), (iqac_coord, Role.IQAC_NBA), (faculty_vr, Role.FACULTY)]:
            if hasattr(u, 'profile') and u.profile.role != r:
                u.profile.role = r
                u.profile.save()

        ay = AcademicYear.objects.filter(is_current=True).first() or AcademicYear.objects.first()
        dept_cse = Department.objects.filter(code='CSE').first() or Department.objects.first()
        if not ay:
            self.stdout.write(self.style.WARNING("No AcademicYear found. Run seed_institution_data first."))
            return

        today = timezone.localdate()

        # 1. Committees
        iqac_comm, _ = Committee.objects.update_or_create(
            code='IQAC-CENTRAL',
            defaults={
                'name': 'Internal Quality Assurance Cell (Central IQAC)',
                'committee_type': CommitteeType.IQAC,
                'department': None,
                'academic_year': ay,
                'chairperson': principal,
                'convener': iqac_coord,
                'mandate': 'Monitor OBE/NBA attainment readiness, academic audits, FDP calendars, and annual quality reports.',
                'is_active': True,
            }
        )
        pac_cse, _ = Committee.objects.update_or_create(
            code='PAC-CSE',
            defaults={
                'name': 'Program Assessment Committee (B.E. CSE)',
                'committee_type': CommitteeType.PAC,
                'department': dept_cse,
                'academic_year': ay,
                'chairperson': hod_cse,
                'convener': faculty_vr,
                'mandate': 'Review CO-PO articulation matrices, CIE-SEE attainment gaps, and course file readiness.',
                'is_active': True,
            }
        )

        # Members
        CommitteeMember.objects.get_or_create(
            committee=iqac_comm, user=principal,
            defaults={'role_in_committee': CommitteeRole.CHAIRPERSON, 'designation_affiliation': 'Principal'}
        )
        CommitteeMember.objects.get_or_create(
            committee=iqac_comm, user=iqac_coord,
            defaults={'role_in_committee': CommitteeRole.CONVENER, 'designation_affiliation': 'IQAC Coordinator'}
        )
        CommitteeMember.objects.get_or_create(
            committee=iqac_comm, user=None, external_name='Dr. S. Narayanan (External Expert)',
            defaults={'role_in_committee': CommitteeRole.EXTERNAL_EXPERT, 'designation_affiliation': 'Professor Emeritus, Autonomous Quality Assessor'}
        )
        CommitteeMember.objects.get_or_create(
            committee=pac_cse, user=hod_cse,
            defaults={'role_in_committee': CommitteeRole.CHAIRPERSON, 'designation_affiliation': 'HOD, CSE'}
        )
        CommitteeMember.objects.get_or_create(
            committee=pac_cse, user=faculty_vr,
            defaults={'role_in_committee': CommitteeRole.CONVENER, 'designation_affiliation': 'Assistant Professor, CSE'}
        )

        # 2. Meetings & Action Items
        mtg1, _ = CommitteeMeeting.objects.update_or_create(
            committee=iqac_comm,
            meeting_number='IQAC-2024-M01',
            defaults={
                'title': 'Annual NBA SAR Readiness & Dual PO Framework Review',
                'meeting_date': today - timedelta(days=30),
                'venue': 'Central IQAC Conference Hall',
                'agenda': '1. Confirm 11-PO vs 12-PO scheme separation.\n2. Audit Criterion 3 course files.\n3. Approve FDP calendar.',
                'attendees_present': 'Dr. Ananth Rao (Chair), Dr. Ramesh Babu (Convener), Dr. Meera Kulkarni, Dr. S. Narayanan (External)',
                'minutes_of_meeting': 'Reviewed scheme coexistence across pre-2025 (12-PO) and 2025+ (11-PO) cohorts. Directed all HODs to finalize CO attainment runs.',
                'resolutions': 'Resolution 1: Lock approved Criterion 3 SAR drafts before audit. Resolution 2: Conduct 5-day OBE FDP.',
                'status': MeetingStatus.APPROVED,
                'recorded_by': iqac_coord,
                'approved_by': principal,
                'approved_at': timezone.now() - timedelta(days=28),
            }
        )
        MeetingActionItem.objects.get_or_create(
            meeting=mtg1,
            description='Verify all 2022-scheme CSE course files contain CO-PO12 pedagogical justifications.',
            defaults={
                'assigned_to': faculty_vr,
                'target_date': today - timedelta(days=5),
                'status': ActionItemStatus.COMPLETED,
                'completion_notes': 'All 12-PO course files verified and uploaded to OBE evidence vault.',
                'completed_at': timezone.now() - timedelta(days=7),
            }
        )
        MeetingActionItem.objects.get_or_create(
            meeting=mtg1,
            description='Collect graduate exit surveys and alumni feedback for indirect PO attainment.',
            defaults={
                'assigned_to': hod_cse,
                'target_date': today + timedelta(days=14),
                'status': ActionItemStatus.IN_PROGRESS,
            }
        )

        # 3. Academic Events & FDPs
        ev1, _ = AcademicEvent.objects.update_or_create(
            title='5-Day Faculty Development Program on Outcome-Based Education & NBA SAR Preparation',
            academic_year=ay,
            defaults={
                'category': EventCategory.FDP,
                'organizing_department': dept_cse,
                'organizing_committee': iqac_comm,
                'coordinator': iqac_coord,
                'resource_person': 'Dr. K. Gopalan, NBA Program Evaluator',
                'start_date': today - timedelta(days=20),
                'end_date': today - timedelta(days=16),
                'venue': 'Main Auditorium',
                'objectives': 'Train faculty on Bloom taxonomy CO writing, direct/indirect attainment rubrics, and 11-PO/12-PO compliance.',
                'outcomes_summary': '28 faculty members completed hands-on CO-PO articulation matrix formulation exercises with avg rating 4.7/5.',
                'target_po_codes': 'PO1, PO5, PO11',
                'nba_criterion_hint': 'Criterion 5 (Faculty Contributions)',
                'status': EventStatus.REPORT_APPROVED,
                'approved_by': principal,
                'approved_at': timezone.now() - timedelta(days=12),
            }
        )
        EventParticipation.objects.get_or_create(
            event=ev1,
            participant_name='Prof. Vikram Reddy',
            defaults={
                'user': faculty_vr,
                'participant_type': ParticipantType.FACULTY,
                'identifier': 'EMP-CSE-012',
                'role': ParticipantRole.PARTICIPANT,
                'attended': True,
                'certificate_issued': True,
                'feedback_rating': 5,
                'feedback_remarks': 'Excellent practical workshop on SAR Criterion 3 tables.'
            }
        )
        EventParticipation.objects.get_or_create(
            event=ev1,
            participant_name='Dr. Meera Kulkarni',
            defaults={
                'user': hod_cse,
                'participant_type': ParticipantType.FACULTY,
                'identifier': 'EMP-CSE-001',
                'role': ParticipantRole.ORGANIZER,
                'attended': True,
                'certificate_issued': True,
                'feedback_rating': 5,
                'feedback_remarks': 'Clear differentiation of 11-PO vs 12-PO regulatory rules.'
            }
        )

        AcademicEvent.objects.update_or_create(
            title='Hands-on Workshop on Microservices & Clean Architecture for Final Year Students',
            academic_year=ay,
            defaults={
                'category': EventCategory.WORKSHOP,
                'organizing_department': dept_cse,
                'organizing_committee': pac_cse,
                'coordinator': faculty_vr,
                'resource_person': 'Ananya Sharma, Principal Engineer, Bengaluru',
                'start_date': today + timedelta(days=10),
                'end_date': today + timedelta(days=11),
                'venue': 'CSE Innovation Lab',
                'objectives': 'Bridge curriculum gap on distributed deployment and automated integration testing.',
                'target_po_codes': 'PO3, PO5, PO9, PO10',
                'nba_criterion_hint': 'Criterion 2 (Curriculum Gap Filling)',
                'status': EventStatus.PLANNED,
            }
        )

        # 4. Quality Initiatives
        QualityInitiative.objects.update_or_create(
            title='Two-Stage Peer Scrutiny of Internal Assessment Question Papers',
            academic_year=ay,
            defaults={
                'committee': pac_cse,
                'department': dept_cse,
                'category': InitiativeCategory.ASSESSMENT,
                'problem_statement': 'Uneven Bloom level distribution across IA-1 and IA-2 question papers detected in previous audit.',
                'action_plan': 'Mandate PAC pre-moderation checklist verifying CO tags and L3/L4 cognitive coverage prior to test printing.',
                'impact_evidence': '100% of Odd Semester CIE papers achieved >= 60% L3+ cognitive questions verified by PAC.',
                'lead_owner': faculty_vr,
                'status': InitiativeStatus.IMPLEMENTED,
                'start_date': today - timedelta(days=45),
                'completion_date': today - timedelta(days=10),
                'approved_by': hod_cse,
            }
        )

        # 5. IQAC Annual Report Snapshot
        if not IQACAnnualReport.objects.filter(academic_year=ay).exists():
            summary = compile_annual_report_summary(ay)
            IQACAnnualReport.objects.create(
                title=f"IQAC Annual Quality Report ({ay.name})",
                academic_year=ay,
                version=1,
                status=AnnualReportStatus.DRAFT,
                is_locked=False,
                compiled_summary=summary,
                executive_narrative="Synthetic Phase 9 baseline annual quality snapshot capturing IQAC governance, FDP reach, and PAC continuous improvement initiatives.",
                created_by=iqac_coord,
            )

        self.stdout.write(self.style.SUCCESS("Phase 9 IQAC, Committees & Events seeding complete!"))
