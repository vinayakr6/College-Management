"""
Models for academic calendar schedules, time slots, section timetables,
and server-side conflict detection engine (faculty, room, and section collisions).
"""

from django.db import models
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from apps.institution.models import AcademicYear, Semester, Section
from apps.academics.models import CourseOffering
from apps.faculty.models import FacultyProfile


class DayOfWeek(models.IntegerChoices):
    MONDAY = 1, _('Monday')
    TUESDAY = 2, _('Tuesday')
    WEDNESDAY = 3, _('Wednesday')
    THURSDAY = 4, _('Thursday')
    FRIDAY = 5, _('Friday')
    SATURDAY = 6, _('Saturday')


class AcademicCalendarEventType(models.TextChoices):
    INSTRUCTION_START = 'INSTRUCTION_START', _('Commencement of Classes')
    INSTRUCTION_END = 'INSTRUCTION_END', _('Last Working Day of Semester')
    CIE_1 = 'CIE_1', _('Continuous Internal Evaluation 1 (CIE-1)')
    CIE_2 = 'CIE_2', _('Continuous Internal Evaluation 2 (CIE-2)')
    CIE_3 = 'CIE_3', _('Continuous Internal Evaluation 3 (CIE-3)')
    SEE_PRACTICAL = 'SEE_PRACTICAL', _('Semester End Examination (Practical)')
    SEE_THEORY = 'SEE_THEORY', _('Semester End Examination (Theory)')
    HOLIDAY = 'HOLIDAY', _('Declared Holiday')
    VACATION = 'VACATION', _('Term Vacation / Inter-Semester Break')
    INSTITUTIONAL = 'INSTITUTIONAL', _('Institutional / College Event')


class AcademicCalendarEvent(models.Model):
    """
    Official institutional and university calendar events per academic year.
    Governs instruction days, internal tests, exams, and institutional milestones.
    """
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name='calendar_events'
    )
    semester = models.ForeignKey(
        Semester,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='calendar_events',
        help_text=_("Specific semester this event applies to, or leave blank for institution-wide.")
    )
    event_type = models.CharField(
        max_length=25,
        choices=AcademicCalendarEventType.choices,
        default=AcademicCalendarEventType.INSTITUTIONAL
    )
    title = models.CharField(max_length=200)
    start_date = models.DateField()
    end_date = models.DateField()
    is_instructional_day = models.BooleanField(
        default=True,
        help_text=_("Whether academic classes are conducted on these dates.")
    )
    circular_number = models.CharField(
        max_length=100,
        blank=True,
        help_text=_("Official circular or notification reference, e.g. VTU/ACA/2026/102")
    )
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['start_date', 'end_date']
        verbose_name = _("Academic Calendar Event")
        verbose_name_plural = _("Academic Calendar Events")

    def __str__(self):
        return f"{self.title} ({self.start_date} to {self.end_date}) [{self.academic_year.name}]"

    def clean(self):
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValidationError({
                'end_date': _("End date cannot be earlier than start date.")
            })


class TimeSlot(models.Model):
    """
    Configurable daily period slot in the institutional bell schedule.
    """
    day_of_week = models.IntegerField(
        choices=DayOfWeek.choices,
        default=DayOfWeek.MONDAY
    )
    slot_number = models.PositiveSmallIntegerField(
        help_text=_("Period order number (1 for Period 1, 2 for Period 2, etc.)")
    )
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_recess_or_lunch = models.BooleanField(
        default=False,
        help_text=_("True for recess, tea, or lunch intervals.")
    )
    label = models.CharField(
        max_length=50,
        blank=True,
        help_text=_("Display label e.g. 'Period 1 (09:00 - 10:00)' or 'Lunch Break'")
    )

    class Meta:
        ordering = ['day_of_week', 'slot_number']
        unique_together = ('day_of_week', 'slot_number')
        verbose_name = _("Time Slot")
        verbose_name_plural = _("Time Slots")

    def __str__(self):
        day = self.get_day_of_week_display()
        time_str = f"{self.start_time.strftime('%H:%M')} - {self.end_time.strftime('%H:%M')}"
        lbl = f" ({self.label})" if self.label else f" (Period {self.slot_number})"
        return f"{day}: {time_str}{lbl}"

    def clean(self):
        if self.start_time and self.end_time and self.start_time >= self.end_time:
            raise ValidationError({
                'end_time': _("End time must be strictly later than start time.")
            })


class TimetableEntry(models.Model):
    """
    Scheduled class session assigning a CourseOffering to a Section, Faculty, TimeSlot, and Room.
    Includes comprehensive server-side conflict detection to prevent collisions.
    """
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name='timetable_entries'
    )
    semester = models.ForeignKey(
        Semester,
        on_delete=models.PROTECT,
        related_name='timetable_entries'
    )
    section = models.ForeignKey(
        Section,
        on_delete=models.CASCADE,
        related_name='timetable_entries'
    )
    course_offering = models.ForeignKey(
        CourseOffering,
        on_delete=models.PROTECT,
        related_name='timetable_entries'
    )
    faculty = models.ForeignKey(
        FacultyProfile,
        on_delete=models.PROTECT,
        related_name='timetable_entries'
    )
    time_slot = models.ForeignKey(
        TimeSlot,
        on_delete=models.PROTECT,
        related_name='timetable_entries'
    )
    room_number = models.CharField(
        max_length=50,
        help_text=_("Lecture hall or laboratory identifier, e.g. LH-301, CSE-LAB-02")
    )
    is_active = models.BooleanField(
        default=True,
        help_text=_("Active timetable entry. Inactive entries do not trigger conflict checks.")
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['time_slot__day_of_week', 'time_slot__slot_number', 'section__name']
        verbose_name = _("Timetable Entry")
        verbose_name_plural = _("Timetable Entries")

    def __str__(self):
        return (
            f"{self.section} | {self.time_slot.get_day_of_week_display()} Slot {self.time_slot.slot_number} "
            f"| {self.course_offering.course.code} ({self.faculty.user.get_full_name() or self.faculty.user.username})"
        )

    def clean(self):
        """
        Server-side conflict detection engine.
        Enforces 3 mandatory rules:
        1. Faculty Collision: One faculty member cannot teach two sessions simultaneously.
        2. Section Collision: One section cannot attend two classes simultaneously.
        3. Room Collision: One classroom/lab cannot host two sessions simultaneously.
        """
        super().clean()

        if not self.is_active:
            return

        room_clean = (self.room_number or "").strip()

        # Check offering matches academic year and semester
        if self.course_offering_id and self.academic_year_id:
            if self.course_offering.academic_year_id != self.academic_year_id:
                raise ValidationError({
                    'course_offering': _("Selected course offering does not belong to the selected academic year.")
                })

        if self.course_offering_id and self.semester_id:
            if self.course_offering.semester_id != self.semester_id:
                raise ValidationError({
                    'course_offering': _("Selected course offering does not belong to the selected semester.")
                })

        # 1. Faculty Collision Check
        if self.faculty_id and self.time_slot_id and self.academic_year_id:
            faculty_clashes = TimetableEntry.objects.filter(
                academic_year=self.academic_year,
                time_slot=self.time_slot,
                faculty=self.faculty,
                is_active=True
            )
            if self.pk:
                faculty_clashes = faculty_clashes.exclude(pk=self.pk)

            if faculty_clashes.exists():
                clash = faculty_clashes.first()
                raise ValidationError({
                    'faculty': _(
                        f"Faculty collision: {self.faculty.full_name} is already scheduled to teach "
                        f"{clash.course_offering.course.code} in Section {clash.section.name} "
                        f"(Room {clash.room_number}) during this time slot."
                    )
                })

        # 2. Section Collision Check
        if self.section_id and self.time_slot_id and self.academic_year_id:
            section_clashes = TimetableEntry.objects.filter(
                academic_year=self.academic_year,
                time_slot=self.time_slot,
                section=self.section,
                is_active=True
            )
            if self.pk:
                section_clashes = section_clashes.exclude(pk=self.pk)

            if section_clashes.exists():
                clash = section_clashes.first()
                raise ValidationError({
                    'section': _(
                        f"Section collision: Section {self.section.name} already has a scheduled class "
                        f"({clash.course_offering.course.code} taught by {clash.faculty.full_name}) "
                        f"during this time slot."
                    )
                })

        # 3. Room Double-Booking Collision Check
        if room_clean and self.time_slot_id and self.academic_year_id:
            room_clashes = TimetableEntry.objects.filter(
                academic_year=self.academic_year,
                time_slot=self.time_slot,
                room_number__iexact=room_clean,
                is_active=True
            )
            if self.pk:
                room_clashes = room_clashes.exclude(pk=self.pk)

            if room_clashes.exists():
                clash = room_clashes.first()
                raise ValidationError({
                    'room_number': _(
                        f"Room collision: Room/Lab '{room_clean}' is already booked by "
                        f"Section {clash.section.name} for {clash.course_offering.course.code} "
                        f"during this time slot."
                    )
                })
