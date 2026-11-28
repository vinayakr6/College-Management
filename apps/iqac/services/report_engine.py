"""
Reporting & CSV export service for IQAC, Committees, Events & Quality Initiatives.
All metrics are strictly derived from persisted database records with zero fabrication.
"""

import csv
from django.db.models import Avg, Count
from django.http import HttpResponse
from django.utils import timezone

from apps.obe.models import NBAEvidenceRecord
from apps.iqac.models import (
    Committee, CommitteeMember, CommitteeMeeting, MeetingStatus,
    MeetingActionItem, ActionItemStatus,
    AcademicEvent, EventCategory, EventStatus, EventParticipation, ParticipantType,
    QualityInitiative, InitiativeStatus
)


def compile_annual_report_summary(academic_year):
    """
    Aggregates verified IQAC operational metrics for an AcademicYear.
    Surfaces governance/documentation gaps transparently instead of fabricating numbers.
    """
    committees = Committee.objects.filter(academic_year=academic_year, is_active=True)
    meetings = CommitteeMeeting.objects.filter(committee__academic_year=academic_year)
    approved_meetings = meetings.filter(status=MeetingStatus.APPROVED)

    action_items = MeetingActionItem.objects.filter(meeting__committee__academic_year=academic_year)
    total_actions = action_items.count()
    completed_actions = action_items.filter(status=ActionItemStatus.COMPLETED).count()
    today = timezone.localdate()
    overdue_actions = action_items.filter(
        status__in=[ActionItemStatus.OPEN, ActionItemStatus.IN_PROGRESS],
        target_date__lt=today
    ).count()

    action_closure_pct = round((completed_actions / total_actions) * 100.0, 1) if total_actions > 0 else 0.0

    events = AcademicEvent.objects.filter(academic_year=academic_year).exclude(status=EventStatus.CANCELLED)
    events_approved = events.filter(status=EventStatus.REPORT_APPROVED).count()
    event_category_breakdown = []
    for code, label in EventCategory.choices:
        cnt = events.filter(category=code).count()
        if cnt > 0:
            event_category_breakdown.append({'code': str(code), 'label': str(label), 'count': cnt})

    participations = EventParticipation.objects.filter(event__in=events, attended=True)
    total_participants = participations.count()
    faculty_participants = participations.filter(participant_type=ParticipantType.FACULTY).count()
    student_participants = participations.filter(participant_type=ParticipantType.STUDENT).count()
    external_participants = participations.filter(participant_type=ParticipantType.EXTERNAL).count()
    certificates_issued = participations.filter(certificate_issued=True).count()
    avg_feedback = participations.filter(feedback_rating__isnull=False).aggregate(avg=Avg('feedback_rating'))['avg']

    initiatives = QualityInitiative.objects.filter(academic_year=academic_year)
    initiatives_implemented = initiatives.filter(
        status__in=[InitiativeStatus.IMPLEMENTED, InitiativeStatus.SUSTAINED]
    ).count()

    linked_evidence_ids = set()
    linked_evidence_ids.update(meetings.filter(linked_evidence__isnull=False).values_list('linked_evidence_id', flat=True))
    linked_evidence_ids.update(events.filter(linked_evidence__isnull=False).values_list('linked_evidence_id', flat=True))
    linked_evidence_ids.update(initiatives.filter(linked_evidence__isnull=False).values_list('linked_evidence_id', flat=True))

    warnings = []
    draft_meetings = meetings.filter(status__in=[MeetingStatus.SCHEDULED, MeetingStatus.MINUTES_DRAFT]).count()
    if draft_meetings > 0:
        warnings.append(f"{draft_meetings} committee meeting(s) have unapproved/pending minutes.")
    if overdue_actions > 0:
        warnings.append(f"{overdue_actions} committee action item(s) are overdue beyond target date.")
    unapproved_events = events.filter(status=EventStatus.COMPLETED).count()
    if unapproved_events > 0:
        warnings.append(f"{unapproved_events} completed academic event(s)/FDP(s) still await outcome report approval.")
    if committees.count() == 0:
        warnings.append("No active committees recorded for this academic year.")

    summary = {
        'academic_year': academic_year.name,
        'committees_count': committees.count(),
        'committee_members_count': CommitteeMember.objects.filter(committee__in=committees, is_active=True).count(),
        'meetings_total': meetings.count(),
        'meetings_approved': approved_meetings.count(),
        'action_items_total': total_actions,
        'action_items_completed': completed_actions,
        'action_items_overdue': overdue_actions,
        'action_closure_pct': action_closure_pct,
        'events_total': events.count(),
        'events_report_approved': events_approved,
        'event_category_breakdown': event_category_breakdown,
        'participants_total': total_participants,
        'participants_faculty': faculty_participants,
        'participants_student': student_participants,
        'participants_external': external_participants,
        'certificates_issued': certificates_issued,
        'avg_event_feedback': round(float(avg_feedback), 2) if avg_feedback is not None else None,
        'initiatives_total': initiatives.count(),
        'initiatives_implemented': initiatives_implemented,
        'linked_nba_evidence_count': len(linked_evidence_ids),
        'total_nba_evidence_vault_count': NBAEvidenceRecord.objects.count(),
        'warnings': warnings,
    }
    return summary


def export_event_participation_csv(event):
    """Exports an AcademicEvent's participation register to CSV."""
    response = HttpResponse(content_type='text/csv')
    safe_title = "".join(c if c.isalnum() or c in ('-', '_') else '_' for c in event.title[:40])
    response['Content-Disposition'] = f'attachment; filename="event_{event.pk}_{safe_title}_participants.csv"'
    writer = csv.writer(response)
    writer.writerow([
        'Event Title', 'Category', 'Start Date', 'End Date',
        'Participant Name', 'Type', 'Identifier (USN/EmpID/Org)',
        'Role', 'Attended', 'Certificate Issued', 'Feedback Rating (1-5)', 'Remarks'
    ])
    for p in event.participations.all():
        writer.writerow([
            event.title,
            event.get_category_display(),
            event.start_date.isoformat(),
            event.end_date.isoformat(),
            p.participant_name,
            p.get_participant_type_display(),
            p.identifier,
            p.get_role_display(),
            'YES' if p.attended else 'NO',
            'YES' if p.certificate_issued else 'NO',
            p.feedback_rating if p.feedback_rating is not None else '-',
            p.feedback_remarks
        ])
    return response


def export_annual_report_csv(report):
    """Exports compiled IQAC Annual Report metrics to CSV."""
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = (
        f'attachment; filename="iqac_annual_report_{report.academic_year.name}_v{report.version}.csv"'
    )
    writer = csv.writer(response)
    writer.writerow(['Metric', 'Value'])
    s = report.compiled_summary or {}
    rows = [
        ('Report Title', report.title),
        ('Academic Year', report.academic_year.name),
        ('Version', f"v{report.version}"),
        ('Status', report.get_status_display()),
        ('Active Committees', s.get('committees_count', 0)),
        ('Active Committee Members', s.get('committee_members_count', 0)),
        ('Meetings Conducted', s.get('meetings_total', 0)),
        ('Meetings Approved', s.get('meetings_approved', 0)),
        ('Action Items Total', s.get('action_items_total', 0)),
        ('Action Items Completed', s.get('action_items_completed', 0)),
        ('Action Items Overdue', s.get('action_items_overdue', 0)),
        ('Action Closure Rate (%)', s.get('action_closure_pct', 0.0)),
        ('Academic Events / FDPs Total', s.get('events_total', 0)),
        ('Events with Approved Reports', s.get('events_report_approved', 0)),
        ('Total Verified Participants', s.get('participants_total', 0)),
        ('Faculty Participants', s.get('participants_faculty', 0)),
        ('Student Participants', s.get('participants_student', 0)),
        ('External Participants', s.get('participants_external', 0)),
        ('Certificates Issued', s.get('certificates_issued', 0)),
        ('Average Event Feedback (1-5)', s.get('avg_event_feedback') or 'N/A'),
        ('Quality Initiatives Total', s.get('initiatives_total', 0)),
        ('Quality Initiatives Implemented/Sustained', s.get('initiatives_implemented', 0)),
        ('Linked NBA Evidence Records', s.get('linked_nba_evidence_count', 0)),
    ]
    for k, v in rows:
        writer.writerow([k, v])
    return response
