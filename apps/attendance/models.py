"""
Models for attendance recording, configurable calculation policies,
session logs, student attendance aggregation, and formal correction/approval workflows.
"""

from decimal import Decimal
from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from apps.institution.models import Section, AcademicRegulationScheme
from apps.academics.models import CourseOffering
from apps.faculty.models import FacultyProfile
from apps.students.models import StudentProfile
from apps.timetable.models import TimeSlot


class AttendancePolicy(models.Model):
    """
    Configurable and versioned attendance calculation rules.
    Standard VTU policy specifies minimum 85% mandatory attendance,
    with condonation granted down to 75% on certified medical/official grounds.
    """
    name = models.CharField(
        max_length=150,
        help_text=_("e.g. VTU Standard Scheme Attendance Policy (85% Mandatory / 75% Condonation)")
    )
    scheme = models.ForeignKey(
        AcademicRegulationScheme,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='attendance_policies',
        help_text=_("Specific regulation scheme this policy applies to, or blank for institution default.")
    )
    effective_from = models.DateField(
        help_text=_("Date from which this calculation policy is effective.")
    )
    minimum_percentage_required = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('85.00'),
        help_text=_("Minimum attendance percentage required for direct eligibility to SEE (VTU standard 85.00%).")
    )
    condonation_percentage_allowed = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('75.00'),
        help_text=_("Lower threshold percentage below which condonation cannot be granted (VTU standard 75.00%).")
    )
    count_od_as_present = models.BooleanField(
        default=True,
        help_text=_("Whether authorized On-Duty (OD) is computed as attended class hours.")
    )
    is_active = models.BooleanField(
        default=True,
        help_text=_("Active status for calculation lookups.")
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-effective_from', '-created_at']
        verbose_name = _("Attendance Policy")
        verbose_name_plural = _("Attendance Policies")

    def __str__(self):
        scheme_tag = f" [{self.scheme.name}]" if self.scheme else " [Institutional Global]"
        return f"{self.name} (Min: {self.minimum_percentage_required}%, Cond: {self.condonation_percentage_allowed}%){scheme_tag}"

    def clean(self):
        if self.condonation_percentage_allowed > self.minimum_percentage_required:
            raise ValidationError({
                'condonation_percentage_allowed': _("Condonation percentage cannot be higher than minimum required percentage.")
            })

    def evaluate_status(self, percentage):
        """
        Evaluates a calculated percentage against policy thresholds.
        Returns a tuple of (status_code, label, badge_class).
        """
        pct = Decimal(str(round(percentage, 2)))
        if pct >= self.minimum_percentage_required:
            return ('ELIGIBLE', 'Eligible for SEE Exam', 'badge-success')
        elif pct >= self.condonation_percentage_allowed:
            return ('CONDONATION_REQUIRED', 'Condonation Required (75%-85%)', 'badge-warning')
        else:
            return ('DETAINED', 'Critical Shortage / NSAR Detained (<75%)', 'badge-danger')

    @classmethod
    def get_policy_for_scheme(cls, scheme=None):
        """
        Retrieves the applicable active attendance policy for a scheme,
        falling back to the latest global active policy.
        """
        if scheme:
            policy = cls.objects.filter(scheme=scheme, is_active=True).first()
            if policy:
                return policy
        policy = cls.objects.filter(scheme__isnull=True, is_active=True).first()
        if policy:
            return policy
        # Fallback in-memory default if no DB record exists
        return cls(
            name="Default VTU Attendance Policy",
            minimum_percentage_required=Decimal('85.00'),
            condonation_percentage_allowed=Decimal('75.00'),
            count_od_as_present=True,
            is_active=True
        )


class SessionType(models.TextChoices):
    THEORY = 'THEORY', _('Theory Lecture')
    LAB = 'LAB', _('Practical / Laboratory')
    TUTORIAL = 'TUTORIAL', _('Tutorial')
    REMEDIAL = 'REMEDIAL', _('Remedial / Revision Class')


class SessionStatus(models.TextChoices):
    CONDUCTED = 'CONDUCTED', _('Conducted')
    CANCELLED = 'CANCELLED', _('Cancelled')
    RESCHEDULED = 'RESCHEDULED', _('Rescheduled')


class ClassSession(models.Model):
    """
    Individual conducted teaching session for a course offering and section.
    """
    course_offering = models.ForeignKey(
        CourseOffering,
        on_delete=models.PROTECT,
        related_name='sessions'
    )
    faculty = models.ForeignKey(
        FacultyProfile,
        on_delete=models.PROTECT,
        related_name='conducted_sessions'
    )
    section = models.ForeignKey(
        Section,
        on_delete=models.PROTECT,
        related_name='sessions'
    )
    session_date = models.DateField()
    time_slot = models.ForeignKey(
        TimeSlot,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sessions'
    )
    session_type = models.CharField(
        max_length=15,
        choices=SessionType.choices,
        default=SessionType.THEORY
    )
    hours_conducted = models.PositiveSmallIntegerField(
        default=1,
        help_text=_("Number of instructional hours (e.g. 1 for lecture, 2 or 3 for lab practical).")
    )
    topic_covered = models.TextField(
        help_text=_("Syllabus topics / practical experiments covered during this session.")
    )
    status = models.CharField(
        max_length=15,
        choices=SessionStatus.choices,
        default=SessionStatus.CONDUCTED
    )
    attendance_taken = models.BooleanField(
        default=False,
        help_text=_("Whether attendance records have been registered for this session.")
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-session_date', '-created_at']
        verbose_name = _("Class Session")
        verbose_name_plural = _("Class Sessions")

    def __str__(self):
        return f"{self.course_offering.course.code} - {self.session_date} (Sec {self.section.name}) [{self.get_session_type_display()}]"

    @property
    def total_records(self):
        return self.attendance_records.count()

    @property
    def present_count(self):
        return self.attendance_records.filter(status=AttendanceStatus.PRESENT).count()

    @property
    def absent_count(self):
        return self.attendance_records.filter(status=AttendanceStatus.ABSENT).count()

    @property
    def od_count(self):
        return self.attendance_records.filter(status=AttendanceStatus.ON_DUTY).count()

    @property
    def attendance_percentage(self):
        total = self.total_records
        if not total:
            return 0.0
        # Present + On Duty
        attended = self.attendance_records.filter(status__in=[AttendanceStatus.PRESENT, AttendanceStatus.ON_DUTY]).count()
        return round((attended / total) * 100, 2)


class AttendanceStatus(models.TextChoices):
    PRESENT = 'PRESENT', _('Present')
    ABSENT = 'ABSENT', _('Absent')
    ON_DUTY = 'ON_DUTY', _('On-Duty (Authorized Institutional / Sports / Placement)')
    MEDICAL = 'MEDICAL', _('Medical Leave (Certified)')


class AttendanceRecord(models.Model):
    """
    Per-student attendance entry for a class session.
    """
    session = models.ForeignKey(
        ClassSession,
        on_delete=models.CASCADE,
        related_name='attendance_records'
    )
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.PROTECT,
        related_name='attendance_records'
    )
    status = models.CharField(
        max_length=15,
        choices=AttendanceStatus.choices,
        default=AttendanceStatus.PRESENT
    )
    remarks = models.CharField(max_length=255, blank=True)
    recorded_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='recorded_attendances'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['student__usn']
        unique_together = ('session', 'student')
        verbose_name = _("Attendance Record")
        verbose_name_plural = _("Attendance Records")

    def __str__(self):
        return f"{self.student.usn} - {self.session.session_date}: {self.get_status_display()}"


class CorrectionStatus(models.TextChoices):
    PENDING = 'PENDING', _('Pending Review')
    APPROVED = 'APPROVED', _('Approved & Applied')
    REJECTED = 'REJECTED', _('Rejected')


class AttendanceCorrectionRequest(models.Model):
    """
    Formal change workflow to alter an already recorded attendance entry.
    Requires HOD or Principal review and authorization with audit traceability.
    """
    attendance_record = models.ForeignKey(
        AttendanceRecord,
        on_delete=models.CASCADE,
        related_name='correction_requests'
    )
    requested_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='requested_attendance_corrections'
    )
    original_status = models.CharField(
        max_length=15,
        choices=AttendanceStatus.choices
    )
    proposed_status = models.CharField(
        max_length=15,
        choices=AttendanceStatus.choices
    )
    reason = models.TextField(
        help_text=_("Documented reason for attendance correction (e.g. late entry approved by Dean, sports OD approval letter).")
    )
    status = models.CharField(
        max_length=15,
        choices=CorrectionStatus.choices,
        default=CorrectionStatus.PENDING
    )
    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_attendance_corrections'
    )
    review_notes = models.TextField(blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = _("Attendance Correction Request")
        verbose_name_plural = _("Attendance Correction Requests")

    def __str__(self):
        return (
            f"Correction for {self.attendance_record.student.usn} on "
            f"{self.attendance_record.session.session_date}: {self.original_status} -> {self.proposed_status} [{self.get_status_display()}]"
        )
