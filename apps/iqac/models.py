"""
Models for Phase 9 Module 1: IQAC, Institutional Committees, Meetings,
Academic Events/Workshops/FDPs, Quality Initiatives, and Annual Quality Reports.
Reuses institutional entities (Department, AcademicYear), faculty/student users,
audit logging, and NBA evidence records.
"""

from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.institution.models import Department, AcademicYear
from apps.obe.models import NBAEvidenceRecord


class CommitteeType(models.TextChoices):
    IQAC = 'IQAC', _('Internal Quality Assurance Cell (IQAC)')
    PAC = 'PAC', _('Program Assessment Committee (PAC)')
    DAB = 'DAB', _('Department Advisory Board (DAB)')
    ACADEMIC_AUDIT = 'ACADEMIC_AUDIT', _('Academic & Administrative Audit Committee')
    ANTI_RAGGING = 'ANTI_RAGGING', _('Anti-Ragging & Discipline Committee')
    GRIEVANCE = 'GRIEVANCE', _('Grievance Redressal Cell')
    RESEARCH_ETHICS = 'RESEARCH_ETHICS', _('Research & Ethics Committee')
    OTHER = 'OTHER', _('Other Statutory / Institutional Committee')


class Committee(models.Model):
    """
    Statutory or academic committee (e.g., College IQAC, Department PAC, DAB).
    Department is optional for institution-wide bodies such as Central IQAC.
    """
    code = models.CharField(
        max_length=30,
        unique=True,
        help_text=_("Unique short identifier, e.g. IQAC-CENTRAL, PAC-CSE, DAB-CSE")
    )
    name = models.CharField(max_length=200)
    committee_type = models.CharField(
        max_length=25,
        choices=CommitteeType.choices,
        default=CommitteeType.IQAC
    )
    department = models.ForeignKey(
        Department,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='committees',
        help_text=_("Leave blank for institution-wide committees such as Central IQAC.")
    )
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name='committees',
        help_text=_("Governing academic year for this committee constitution.")
    )
    chairperson = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='chaired_committees'
    )
    convener = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='convened_committees'
    )
    mandate = models.TextField(
        blank=True,
        help_text=_("Scope, frequency of meetings, and quality/accreditation mandate.")
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['committee_type', 'code']
        verbose_name = _("Committee")
        verbose_name_plural = _("Committees")

    def __str__(self):
        return f"{self.code} - {self.name} ({self.academic_year.name})"


class CommitteeRole(models.TextChoices):
    CHAIRPERSON = 'CHAIRPERSON', _('Chairperson')
    CONVENER = 'CONVENER', _('Convener / Coordinator')
    FACULTY_MEMBER = 'FACULTY_MEMBER', _('Faculty Member')
    EXTERNAL_EXPERT = 'EXTERNAL_EXPERT', _('External Academic / Quality Expert')
    INDUSTRY_EXPERT = 'INDUSTRY_EXPERT', _('Industry Representative')
    ALUMNI_REP = 'ALUMNI_REP', _('Alumni Representative')
    STUDENT_REP = 'STUDENT_REP', _('Student Representative')
    ADMIN_REP = 'ADMIN_REP', _('Administrative / Management Representative')


class CommitteeMember(models.Model):
    """
    Membership roster supporting internal users as well as external industry/academic nominees.
    """
    committee = models.ForeignKey(
        Committee,
        on_delete=models.CASCADE,
        related_name='members'
    )
    user = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='committee_memberships',
        help_text=_("Select institutional user account (leave blank for external experts).")
    )
    external_name = models.CharField(
        max_length=150,
        blank=True,
        help_text=_("Full name if member is an external/industry/alumni invitee without a system login.")
    )
    designation_affiliation = models.CharField(
        max_length=200,
        blank=True,
        help_text=_("e.g. Principal Scientist at TechCorp, or Professor, CSE")
    )
    role_in_committee = models.CharField(
        max_length=25,
        choices=CommitteeRole.choices,
        default=CommitteeRole.FACULTY_MEMBER
    )
    appointed_date = models.DateField(default=timezone.localdate)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['committee', 'role_in_committee', 'id']
        verbose_name = _("Committee Member")
        verbose_name_plural = _("Committee Members")

    def clean(self):
        super().clean()
        if not self.user and not self.external_name.strip():
            raise ValidationError(
                _("Either an institutional user account or an external member name must be provided.")
            )

    @property
    def display_name(self):
        if self.user:
            return self.user.get_full_name() or self.user.username
        return self.external_name

    def __str__(self):
        return f"{self.display_name} - {self.get_role_in_committee_display()} ({self.committee.code})"


class MeetingStatus(models.TextChoices):
    SCHEDULED = 'SCHEDULED', _('Scheduled (Agenda Issued)')
    MINUTES_DRAFT = 'MINUTES_DRAFT', _('Minutes Recorded (Pending Approval)')
    APPROVED = 'APPROVED', _('Approved & Signed Off')
    CANCELLED = 'CANCELLED', _('Cancelled')


class CommitteeMeeting(models.Model):
    """
    Formal committee meeting tracking agenda, attendance quorum, minutes,
    resolutions, approval workflow, and optional link to NBA Evidence.
    """
    committee = models.ForeignKey(
        Committee,
        on_delete=models.CASCADE,
        related_name='meetings'
    )
    meeting_number = models.CharField(
        max_length=40,
        help_text=_("e.g. IQAC-2024-M01")
    )
    title = models.CharField(max_length=255)
    meeting_date = models.DateField()
    start_time = models.TimeField(null=True, blank=True)
    venue = models.CharField(max_length=150, default="IQAC Board Room")
    agenda = models.TextField(help_text=_("Structured agenda items circulated prior to meeting."))
    attendees_present = models.TextField(
        blank=True,
        help_text=_("Names/roles of members present and quorum verification.")
    )
    minutes_of_meeting = models.TextField(
        blank=True,
        help_text=_("Detailed deliberations and recorded minutes.")
    )
    resolutions = models.TextField(
        blank=True,
        help_text=_("Formal resolutions passed during the meeting.")
    )
    status = models.CharField(
        max_length=20,
        choices=MeetingStatus.choices,
        default=MeetingStatus.SCHEDULED
    )
    recorded_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='recorded_iqac_meetings'
    )
    approved_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='approved_iqac_meetings'
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    linked_evidence = models.ForeignKey(
        NBAEvidenceRecord,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='iqac_meetings',
        help_text=_("Optional NBA SAR evidence record linked to these approved minutes.")
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-meeting_date', '-created_at']
        unique_together = ('committee', 'meeting_number')
        verbose_name = _("Committee Meeting")
        verbose_name_plural = _("Committee Meetings")

    def clean(self):
        super().clean()
        if self.status == MeetingStatus.APPROVED and not self.minutes_of_meeting.strip():
            raise ValidationError(
                {'minutes_of_meeting': _("Minutes must be recorded before approving a meeting.")}
            )

    def __str__(self):
        return f"[{self.meeting_number}] {self.title} ({self.meeting_date})"


class ActionItemStatus(models.TextChoices):
    OPEN = 'OPEN', _('Open')
    IN_PROGRESS = 'IN_PROGRESS', _('In Progress')
    COMPLETED = 'COMPLETED', _('Completed')
    DEFERRED = 'DEFERRED', _('Deferred')


class MeetingActionItem(models.Model):
    """
    Action item arising from a committee meeting with assignee, deadline,
    and mandatory completion remarks.
    """
    meeting = models.ForeignKey(
        CommitteeMeeting,
        on_delete=models.CASCADE,
        related_name='action_items'
    )
    description = models.TextField(help_text=_("Specific follow-up action required."))
    assigned_to = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='iqac_action_items'
    )
    target_date = models.DateField()
    status = models.CharField(
        max_length=20,
        choices=ActionItemStatus.choices,
        default=ActionItemStatus.OPEN
    )
    completion_notes = models.TextField(
        blank=True,
        help_text=_("Required evidence/notes when marking action item completed.")
    )
    completed_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['target_date', 'status']
        verbose_name = _("Meeting Action Item")
        verbose_name_plural = _("Meeting Action Items")

    def clean(self):
        super().clean()
        if self.status == ActionItemStatus.COMPLETED and not self.completion_notes.strip():
            raise ValidationError(
                {'completion_notes': _("Completion notes are required before closing an action item.")}
            )

    @property
    def is_overdue(self):
        if self.status in [ActionItemStatus.OPEN, ActionItemStatus.IN_PROGRESS]:
            return self.target_date < timezone.localdate()
        return False

    def __str__(self):
        return f"{self.meeting.meeting_number}: {self.description[:50]} ({self.get_status_display()})"


class EventCategory(models.TextChoices):
    FDP = 'FDP', _('Faculty Development Program (FDP)')
    WORKSHOP = 'WORKSHOP', _('Hands-on Technical Workshop')
    SEMINAR = 'SEMINAR', _('Seminar / Guest Lecture')
    CONFERENCE = 'CONFERENCE', _('Conference / Symposium')
    IQAC_AWARENESS = 'IQAC_AWARENESS', _('IQAC / OBE / NBA Awareness Session')
    STUDENT_DEV = 'STUDENT_DEV', _('Student Skill Development / Hackathon')


class EventStatus(models.TextChoices):
    PLANNED = 'PLANNED', _('Planned')
    ONGOING = 'ONGOING', _('Ongoing')
    COMPLETED = 'COMPLETED', _('Completed (Report Pending)')
    REPORT_APPROVED = 'REPORT_APPROVED', _('Report Verified & Approved')
    CANCELLED = 'CANCELLED', _('Cancelled')


class AcademicEvent(models.Model):
    """
    FDPs, workshops, seminars, and IQAC awareness programs with outcome alignment,
    participant registers, feedback capture, and optional NBA evidence linkage.
    """
    title = models.CharField(max_length=255)
    category = models.CharField(
        max_length=20,
        choices=EventCategory.choices,
        default=EventCategory.WORKSHOP
    )
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name='academic_events'
    )
    organizing_department = models.ForeignKey(
        Department,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='academic_events',
        help_text=_("Leave blank for institution-wide Central IQAC events.")
    )
    organizing_committee = models.ForeignKey(
        Committee,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='organized_events'
    )
    coordinator = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='coordinated_events'
    )
    resource_person = models.CharField(
        max_length=255,
        blank=True,
        help_text=_("Speaker/Trainer name, designation, and organization.")
    )
    start_date = models.DateField()
    end_date = models.DateField()
    venue = models.CharField(max_length=150, default="Main Seminar Hall")
    objectives = models.TextField(help_text=_("Learning or quality improvement objectives."))
    outcomes_summary = models.TextField(
        blank=True,
        help_text=_("Observed outcomes, feedback summary, and impact report.")
    )
    target_po_codes = models.CharField(
        max_length=120,
        blank=True,
        help_text=_("Relevant POs addressed, e.g. PO5, PO9, PO10 (adhere to applicable scheme PO list).")
    )
    nba_criterion_hint = models.CharField(
        max_length=100,
        blank=True,
        help_text=_("e.g. Criterion 2 (Teaching-Learning) or Criterion 5 (Faculty Contributions)")
    )
    linked_evidence = models.ForeignKey(
        NBAEvidenceRecord,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='academic_events'
    )
    status = models.CharField(
        max_length=20,
        choices=EventStatus.choices,
        default=EventStatus.PLANNED
    )
    approved_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='approved_academic_events'
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-start_date', 'title']
        verbose_name = _("Academic Event / FDP")
        verbose_name_plural = _("Academic Events & FDPs")

    def clean(self):
        super().clean()
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({'end_date': _("End date cannot be earlier than start date.")})
        if self.status == EventStatus.REPORT_APPROVED and not self.outcomes_summary.strip():
            raise ValidationError(
                {'outcomes_summary': _("Outcomes summary is required before approving the event report.")}
            )

    @property
    def duration_days(self):
        if self.start_date and self.end_date:
            return (self.end_date - self.start_date).days + 1
        return 1

    def __str__(self):
        return f"[{self.get_category_display()}] {self.title} ({self.start_date})"


class ParticipantType(models.TextChoices):
    FACULTY = 'FACULTY', _('Faculty')
    STUDENT = 'STUDENT', _('Student')
    EXTERNAL = 'EXTERNAL', _('External Delegate')


class ParticipantRole(models.TextChoices):
    PARTICIPANT = 'PARTICIPANT', _('Participant')
    RESOURCE_PERSON = 'RESOURCE_PERSON', _('Resource Person')
    ORGANIZER = 'ORGANIZER', _('Organizing Member')
    VOLUNTEER = 'VOLUNTEER', _('Student Volunteer')


class EventParticipation(models.Model):
    """
    Persisted participation register, attendance, certificate issuance,
    and post-event feedback ratings for academic events & FDPs.
    """
    event = models.ForeignKey(
        AcademicEvent,
        on_delete=models.CASCADE,
        related_name='participations'
    )
    user = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='event_participations'
    )
    participant_name = models.CharField(max_length=150)
    participant_type = models.CharField(
        max_length=15,
        choices=ParticipantType.choices,
        default=ParticipantType.FACULTY
    )
    identifier = models.CharField(
        max_length=60,
        blank=True,
        help_text=_("USN, Employee ID, or External Institution name.")
    )
    role = models.CharField(
        max_length=20,
        choices=ParticipantRole.choices,
        default=ParticipantRole.PARTICIPANT
    )
    attended = models.BooleanField(default=True)
    certificate_issued = models.BooleanField(default=False)
    feedback_rating = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text=_("Optional rating on 1 to 5 scale.")
    )
    feedback_remarks = models.CharField(max_length=255, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['event', 'participant_type', 'participant_name']
        verbose_name = _("Event Participation Record")
        verbose_name_plural = _("Event Participation Records")

    def clean(self):
        super().clean()
        if self.feedback_rating is not None and not (1 <= self.feedback_rating <= 5):
            raise ValidationError({'feedback_rating': _("Feedback rating must be between 1 and 5.")})

    def __str__(self):
        return f"{self.participant_name} ({self.get_role_display()}) - {self.event.title}"


class InitiativeCategory(models.TextChoices):
    CURRICULUM = 'CURRICULUM', _('Curriculum Enrichment & OBE')
    PEDAGOGY = 'PEDAGOGY', _('Teaching-Learning Innovation')
    ASSESSMENT = 'ASSESSMENT', _('Assessment & Evaluation Reform')
    GOVERNANCE = 'GOVERNANCE', _('Governance & Academic Audit')
    RESEARCH_INNOVATION = 'RESEARCH_INNOVATION', _('Research & Innovation Ecosystem')
    STUDENT_SUPPORT = 'STUDENT_SUPPORT', _('Student Mentoring & Support')
    GREEN_CAMPUS = 'GREEN_CAMPUS', _('Sustainability & Green Campus')


class InitiativeStatus(models.TextChoices):
    PROPOSED = 'PROPOSED', _('Proposed')
    APPROVED = 'APPROVED', _('Approved by IQAC')
    IN_PROGRESS = 'IN_PROGRESS', _('Implementation In Progress')
    IMPLEMENTED = 'IMPLEMENTED', _('Implemented & Verified')
    SUSTAINED = 'SUSTAINED', _('Sustained Institutional Practice')


class QualityInitiative(models.Model):
    """
    Institutional or departmental quality improvement initiative tracked by IQAC.
    """
    title = models.CharField(max_length=255)
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name='quality_initiatives'
    )
    committee = models.ForeignKey(
        Committee,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='quality_initiatives'
    )
    department = models.ForeignKey(
        Department,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='quality_initiatives',
        help_text=_("Leave blank for institution-wide initiatives.")
    )
    category = models.CharField(
        max_length=25,
        choices=InitiativeCategory.choices,
        default=InitiativeCategory.PEDAGOGY
    )
    problem_statement = models.TextField(help_text=_("Gap or audit observation motivating the initiative."))
    action_plan = models.TextField(help_text=_("Structured intervention steps and measurable KPIs."))
    impact_evidence = models.TextField(
        blank=True,
        help_text=_("Observed measurable impact (mandatory before marking Implemented/Sustained).")
    )
    linked_evidence = models.ForeignKey(
        NBAEvidenceRecord,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='quality_initiatives'
    )
    lead_owner = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='led_quality_initiatives'
    )
    status = models.CharField(
        max_length=20,
        choices=InitiativeStatus.choices,
        default=InitiativeStatus.PROPOSED
    )
    start_date = models.DateField(default=timezone.localdate)
    completion_date = models.DateField(null=True, blank=True)
    approved_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='approved_quality_initiatives'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-academic_year__start_date', '-created_at']
        verbose_name = _("IQAC Quality Initiative")
        verbose_name_plural = _("IQAC Quality Initiatives")

    def clean(self):
        super().clean()
        if self.completion_date and self.start_date and self.completion_date < self.start_date:
            raise ValidationError({'completion_date': _("Completion date cannot precede start date.")})
        if self.status in [InitiativeStatus.IMPLEMENTED, InitiativeStatus.SUSTAINED] and not self.impact_evidence.strip():
            raise ValidationError(
                {'impact_evidence': _("Measurable impact evidence must be documented before marking as Implemented/Sustained.")}
            )

    def __str__(self):
        return f"[{self.academic_year.name}] {self.title} ({self.get_status_display()})"


class AnnualReportStatus(models.TextChoices):
    DRAFT = 'DRAFT', _('Draft Compilation')
    IQAC_REVIEW = 'IQAC_REVIEW', _('Submitted for IQAC Review')
    APPROVED = 'APPROVED', _('Approved & Frozen by Principal')


class IQACAnnualReport(models.Model):
    """
    Versioned, reproducible IQAC Annual Quality Report (AQAR-aligned summary).
    Captures exact metrics derived solely from persisted records for an Academic Year.
    Becomes immutable once frozen/approved.
    """
    title = models.CharField(max_length=255)
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name='iqac_annual_reports'
    )
    version = models.PositiveIntegerField(default=1)
    status = models.CharField(
        max_length=20,
        choices=AnnualReportStatus.choices,
        default=AnnualReportStatus.DRAFT
    )
    is_locked = models.BooleanField(default=False)
    compiled_summary = models.JSONField(
        default=dict,
        help_text=_("Snapshot of real persisted counts: committees, meetings, action item closures, FDPs, participants, initiatives, evidence.")
    )
    executive_narrative = models.TextField(
        blank=True,
        help_text=_("IQAC Coordinator & Principal executive summary and roadmap.")
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='created_iqac_reports'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    approved_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='approved_iqac_reports'
    )
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-academic_year__start_date', '-version']
        unique_together = ('academic_year', 'version')
        verbose_name = _("IQAC Annual Report")
        verbose_name_plural = _("IQAC Annual Reports")

    def clean(self):
        super().clean()
        if self.pk:
            old = IQACAnnualReport.objects.filter(pk=self.pk).first()
            if old and old.is_locked:
                if (old.compiled_summary != self.compiled_summary or
                    old.executive_narrative != self.executive_narrative):
                    raise ValidationError(
                        _("This IQAC Annual Report is locked/approved and cannot be modified. Generate a new version instead.")
                    )

    def freeze(self, user):
        self.status = AnnualReportStatus.APPROVED
        self.is_locked = True
        self.approved_by = user
        self.approved_at = timezone.now()
        self.save()

    def __str__(self):
        lock_str = " [LOCKED]" if self.is_locked else ""
        return f"{self.title} v{self.version} ({self.get_status_display()}){lock_str}"
