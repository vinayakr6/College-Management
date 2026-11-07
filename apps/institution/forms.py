"""
Forms for institution structure, regulation schemes, and cohort management.
"""

from django import forms
from .models import AcademicRegulationScheme, Cohort, Department, Program, AcademicYear, OutcomeFrameworkType, VerificationStatus


class AcademicRegulationSchemeForm(forms.ModelForm):
    class Meta:
        model = AcademicRegulationScheme
        fields = (
            'name', 'scheme_year', 'outcome_framework', 'total_credits_required',
            'grading_system_summary', 'source_document_title', 'source_document_ref_no',
            'issuing_authority', 'verification_status', 'verification_remarks',
            'is_active_for_admissions'
        )
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. VTU 2025 Scheme'}),
            'scheme_year': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 2025'}),
            'outcome_framework': forms.Select(attrs={'class': 'form-control'}),
            'total_credits_required': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '160'}),
            'grading_system_summary': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'source_document_title': forms.TextInput(attrs={'class': 'form-control'}),
            'source_document_ref_no': forms.TextInput(attrs={'class': 'form-control'}),
            'issuing_authority': forms.TextInput(attrs={'class': 'form-control'}),
            'verification_status': forms.Select(attrs={'class': 'form-control'}),
            'verification_remarks': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'is_active_for_admissions': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class CohortForm(forms.ModelForm):
    class Meta:
        model = Cohort
        fields = (
            'program', 'admission_academic_year', 'name', 'regulation_scheme',
            'intake_capacity', 'expected_graduation_year', 'is_active'
        )
        widgets = {
            'program': forms.Select(attrs={'class': 'form-control'}),
            'admission_academic_year': forms.Select(attrs={'class': 'form-control'}),
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. BE-CSE 2025-2029 Batch'}),
            'regulation_scheme': forms.Select(attrs={'class': 'form-control'}),
            'intake_capacity': forms.NumberInput(attrs={'class': 'form-control'}),
            'expected_graduation_year': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '2029'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
