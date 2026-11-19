from django import forms
from django.utils.translation import gettext_lazy as _
from .models import ExaminationSession, GradingPolicy, CourseExamResult, ResultPublicationState


class ExaminationSessionForm(forms.ModelForm):
    class Meta:
        model = ExaminationSession
        fields = ['academic_year', 'name', 'session_code', 'exam_type', 'start_date', 'end_date', 'is_active']
        widgets = {
            'academic_year': forms.Select(attrs={'class': 'form-select'}),
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. VTU Odd Semester Exams - Jan/Feb 2025'}),
            'session_code': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. VTU-2024-ODD-REG'}),
            'exam_type': forms.Select(attrs={'class': 'form-select'}),
            'start_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'end_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        start = cleaned_data.get('start_date')
        end = cleaned_data.get('end_date')
        if start and end and start > end:
            self.add_error('end_date', _("End date cannot be earlier than start date."))
        return cleaned_data


class GradingPolicyForm(forms.ModelForm):
    class Meta:
        model = GradingPolicy
        fields = ['name', 'scheme', 'effective_from', 'min_see_passing_percentage', 'min_total_passing_percentage', 'version', 'is_active']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. VTU 10-Point Absolute Grading Policy'}),
            'scheme': forms.Select(attrs={'class': 'form-select'}),
            'effective_from': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'min_see_passing_percentage': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'min_total_passing_percentage': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'version': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
