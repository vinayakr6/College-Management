"""
Forms for Recruiting Partners, Placement Drives, Student Applications,
Internships, and Pre-Placement Trainings.
"""

from django import forms
from .models import (
    PlacementApplication, PlacementDrive, RecruitingPartner,
    StudentInternship, TrainingProgram
)


class RecruitingPartnerForm(forms.ModelForm):
    class Meta:
        model = RecruitingPartner
        fields = ['name', 'industry_sector', 'partner_tier', 'website', 'hr_contact_name', 'hr_contact_email', 'is_active']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-input'}),
            'industry_sector': forms.TextInput(attrs={'class': 'form-input'}),
            'partner_tier': forms.Select(attrs={'class': 'form-select'}),
            'website': forms.URLInput(attrs={'class': 'form-input'}),
            'hr_contact_name': forms.TextInput(attrs={'class': 'form-input'}),
            'hr_contact_email': forms.EmailInput(attrs={'class': 'form-input'}),
        }


class PlacementDriveForm(forms.ModelForm):
    class Meta:
        model = PlacementDrive
        fields = [
            'drive_code', 'company', 'academic_year', 'drive_type', 'job_role',
            'package_lpa', 'stipend_inr', 'eligible_programs', 'min_cgpa_cutoff',
            'application_deadline', 'drive_date', 'status', 'coordinator', 'description'
        ]
        widgets = {
            'drive_code': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. PLC-2024-INFY-01'}),
            'company': forms.Select(attrs={'class': 'form-select'}),
            'academic_year': forms.Select(attrs={'class': 'form-select'}),
            'drive_type': forms.Select(attrs={'class': 'form-select'}),
            'job_role': forms.TextInput(attrs={'class': 'form-input'}),
            'package_lpa': forms.NumberInput(attrs={'class': 'form-input', 'step': '0.01'}),
            'stipend_inr': forms.NumberInput(attrs={'class': 'form-input', 'step': '0.01'}),
            'eligible_programs': forms.SelectMultiple(attrs={'class': 'form-select', 'size': 4}),
            'min_cgpa_cutoff': forms.NumberInput(attrs={'class': 'form-input', 'step': '0.01', 'min': 0, 'max': 10}),
            'application_deadline': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
            'drive_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'coordinator': forms.Select(attrs={'class': 'form-select'}),
            'description': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 3}),
        }


class StudentApplyDriveForm(forms.Form):
    reported_cgpa = forms.DecimalField(
        max_digits=4,
        decimal_places=2,
        min_value=0,
        max_value=10,
        widget=forms.NumberInput(attrs={'class': 'form-input', 'step': '0.01', 'placeholder': 'Current CGPA e.g. 8.25'})
    )
    remarks = forms.CharField(
        max_length=255,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Resume link / skill highlights (optional)'})
    )


class ApplicationOfferUpdateForm(forms.ModelForm):
    class Meta:
        model = PlacementApplication
        fields = ['status', 'offered_ctc_lpa', 'offer_letter_ref', 'remarks']
        widgets = {
            'status': forms.Select(attrs={'class': 'form-select'}),
            'offered_ctc_lpa': forms.NumberInput(attrs={'class': 'form-input', 'step': '0.01'}),
            'offer_letter_ref': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Offer Letter ID'}),
            'remarks': forms.TextInput(attrs={'class': 'form-input'}),
        }


class StudentInternshipForm(forms.ModelForm):
    class Meta:
        model = StudentInternship
        fields = [
            'student', 'academic_year', 'organization_name', 'domain',
            'external_mentor', 'faculty_mentor', 'start_date', 'end_date',
            'duration_weeks', 'stipend_inr', 'report_submitted'
        ]
        widgets = {
            'student': forms.Select(attrs={'class': 'form-select'}),
            'academic_year': forms.Select(attrs={'class': 'form-select'}),
            'organization_name': forms.TextInput(attrs={'class': 'form-input'}),
            'domain': forms.TextInput(attrs={'class': 'form-input'}),
            'external_mentor': forms.TextInput(attrs={'class': 'form-input'}),
            'faculty_mentor': forms.Select(attrs={'class': 'form-select'}),
            'start_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
            'end_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
            'duration_weeks': forms.NumberInput(attrs={'class': 'form-input', 'min': 1}),
            'stipend_inr': forms.NumberInput(attrs={'class': 'form-input', 'step': '0.01'}),
        }


class InternshipEvaluationForm(forms.ModelForm):
    class Meta:
        model = StudentInternship
        fields = ['status', 'report_submitted', 'evaluation_score', 'evaluation_remarks']
        widgets = {
            'status': forms.Select(attrs={'class': 'form-select'}),
            'evaluation_score': forms.NumberInput(attrs={'class': 'form-input', 'step': '0.01', 'min': 0, 'max': 100}),
            'evaluation_remarks': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 2}),
        }


class TrainingProgramForm(forms.ModelForm):
    class Meta:
        model = TrainingProgram
        fields = [
            'title', 'academic_year', 'department', 'trainer_or_vendor',
            'focus_area', 'start_date', 'end_date', 'participants_count',
            'status', 'coordinator', 'notes'
        ]
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-input'}),
            'academic_year': forms.Select(attrs={'class': 'form-select'}),
            'department': forms.Select(attrs={'class': 'form-select'}),
            'trainer_or_vendor': forms.TextInput(attrs={'class': 'form-input'}),
            'focus_area': forms.TextInput(attrs={'class': 'form-input'}),
            'start_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
            'end_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
            'participants_count': forms.NumberInput(attrs={'class': 'form-input', 'min': 0}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'coordinator': forms.Select(attrs={'class': 'form-select'}),
            'notes': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 2}),
        }
