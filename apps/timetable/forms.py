from django import forms
from django.utils.translation import gettext_lazy as _
from .models import AcademicCalendarEvent, TimeSlot, TimetableEntry
from apps.institution.models import AcademicYear, Semester, Section
from apps.faculty.models import FacultyProfile
from apps.academics.models import CourseOffering


class AcademicCalendarEventForm(forms.ModelForm):
    class Meta:
        model = AcademicCalendarEvent
        fields = [
            'academic_year', 'semester', 'event_type', 'title',
            'start_date', 'end_date', 'is_instructional_day',
            'circular_number', 'description'
        ]
        widgets = {
            'academic_year': forms.Select(attrs={'class': 'form-select'}),
            'semester': forms.Select(attrs={'class': 'form-select'}),
            'event_type': forms.Select(attrs={'class': 'form-select'}),
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Commencement of 5th Sem Classes'}),
            'start_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'end_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'is_instructional_day': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'circular_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. VTU/BOS/2026/045'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

    def clean(self):
        cleaned_data = super().clean()
        start = cleaned_data.get('start_date')
        end = cleaned_data.get('end_date')
        if start and end and start > end:
            self.add_error('end_date', _("End date cannot be earlier than start date."))
        return cleaned_data


class TimeSlotForm(forms.ModelForm):
    class Meta:
        model = TimeSlot
        fields = ['day_of_week', 'slot_number', 'start_time', 'end_time', 'is_recess_or_lunch', 'label']
        widgets = {
            'day_of_week': forms.Select(attrs={'class': 'form-select'}),
            'slot_number': forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'max': 12}),
            'start_time': forms.TimeInput(attrs={'class': 'form-control', 'type': 'time'}),
            'end_time': forms.TimeInput(attrs={'class': 'form-control', 'type': 'time'}),
            'is_recess_or_lunch': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'label': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Period 1, Lunch Break'}),
        }


class TimetableEntryForm(forms.ModelForm):
    class Meta:
        model = TimetableEntry
        fields = [
            'academic_year', 'semester', 'section', 'course_offering',
            'faculty', 'time_slot', 'room_number', 'is_active'
        ]
        widgets = {
            'academic_year': forms.Select(attrs={'class': 'form-select'}),
            'semester': forms.Select(attrs={'class': 'form-select'}),
            'section': forms.Select(attrs={'class': 'form-select'}),
            'course_offering': forms.Select(attrs={'class': 'form-select'}),
            'faculty': forms.Select(attrs={'class': 'form-select'}),
            'time_slot': forms.Select(attrs={'class': 'form-select'}),
            'room_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. LH-301, CSE-LAB-01'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        instance = getattr(self, 'instance', None)
        if not instance:
            instance = TimetableEntry()

        # Update instance attributes from cleaned_data for model-level clean()
        for field, value in cleaned_data.items():
            setattr(instance, field, value)

        try:
            instance.clean()
        except forms.ValidationError as e:
            if hasattr(e, 'message_dict'):
                for f, msgs in e.message_dict.items():
                    for m in msgs:
                        self.add_error(f if f in self.fields else None, m)
            else:
                self.add_error(None, e.message)
        return cleaned_data
