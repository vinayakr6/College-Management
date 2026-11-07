from django.contrib import admin
from .models import AcademicCalendarEvent, TimeSlot, TimetableEntry


@admin.register(AcademicCalendarEvent)
class AcademicCalendarEventAdmin(admin.ModelAdmin):
    list_display = ('title', 'event_type', 'academic_year', 'start_date', 'end_date', 'is_instructional_day')
    list_filter = ('event_type', 'academic_year', 'is_instructional_day')
    search_fields = ('title', 'circular_number', 'description')


@admin.register(TimeSlot)
class TimeSlotAdmin(admin.ModelAdmin):
    list_display = ('day_of_week', 'slot_number', 'start_time', 'end_time', 'label', 'is_recess_or_lunch')
    list_filter = ('day_of_week', 'is_recess_or_lunch')
    ordering = ('day_of_week', 'slot_number')


@admin.register(TimetableEntry)
class TimetableEntryAdmin(admin.ModelAdmin):
    list_display = ('section', 'time_slot', 'course_offering', 'faculty', 'room_number', 'academic_year', 'is_active')
    list_filter = ('academic_year', 'semester', 'section', 'is_active')
    search_fields = ('room_number', 'course_offering__course__code', 'course_offering__course__title', 'faculty__user__first_name')
