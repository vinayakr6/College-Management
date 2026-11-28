"""
Forms for Research Publications, Funded Grants/Consultancy, Patents,
and Scheme-Aware Student Projects.
"""

from django import forms
from .models import (
    PatentRecord, ResearchGrantConsultancy, ResearchPublication,
    StudentProject, StudentProjectMember
)


class ResearchPublicationForm(forms.ModelForm):
    class Meta:
        model = ResearchPublication
        fields = [
            'title', 'publication_type', 'journal_or_conference_name',
            'issn_isbn', 'doi_or_url', 'academic_year', 'department',
            'co_authors_text', 'publication_date', 'volume_issue_pages',
            'indexing', 'citation_count', 'status'
        ]
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-input'}),
            'publication_type': forms.Select(attrs={'class': 'form-select'}),
            'journal_or_conference_name': forms.TextInput(attrs={'class': 'form-input'}),
            'issn_isbn': forms.TextInput(attrs={'class': 'form-input'}),
            'doi_or_url': forms.TextInput(attrs={'class': 'form-input'}),
            'academic_year': forms.Select(attrs={'class': 'form-select'}),
            'department': forms.Select(attrs={'class': 'form-select'}),
            'co_authors_text': forms.TextInput(attrs={'class': 'form-input'}),
            'publication_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
            'volume_issue_pages': forms.TextInput(attrs={'class': 'form-input'}),
            'indexing': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'SCI, Scopus, IEEE Xplore...'}),
            'citation_count': forms.NumberInput(attrs={'class': 'form-input', 'min': 0}),
            'status': forms.Select(attrs={'class': 'form-select'}),
        }


class ResearchGrantConsultancyForm(forms.ModelForm):
    class Meta:
        model = ResearchGrantConsultancy
        fields = [
            'project_code', 'title', 'engagement_type', 'funding_agency',
            'academic_year', 'department', 'principal_investigator',
            'co_investigators', 'sanctioned_amount_inr', 'amount_received_inr',
            'start_date', 'end_date', 'status', 'deliverables_summary'
        ]
        widgets = {
            'project_code': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. DST-SERB-2024-01'}),
            'title': forms.TextInput(attrs={'class': 'form-input'}),
            'engagement_type': forms.Select(attrs={'class': 'form-select'}),
            'funding_agency': forms.TextInput(attrs={'class': 'form-input'}),
            'academic_year': forms.Select(attrs={'class': 'form-select'}),
            'department': forms.Select(attrs={'class': 'form-select'}),
            'principal_investigator': forms.Select(attrs={'class': 'form-select'}),
            'co_investigators': forms.TextInput(attrs={'class': 'form-input'}),
            'sanctioned_amount_inr': forms.NumberInput(attrs={'class': 'form-input', 'step': '0.01'}),
            'amount_received_inr': forms.NumberInput(attrs={'class': 'form-input', 'step': '0.01'}),
            'start_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
            'end_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'deliverables_summary': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 3}),
        }


class PatentRecordForm(forms.ModelForm):
    class Meta:
        model = PatentRecord
        fields = [
            'application_number', 'title', 'academic_year', 'department',
            'lead_inventor', 'inventors_list', 'filing_date', 'publication_date',
            'grant_date', 'patent_office', 'status', 'abstract'
        ]
        widgets = {
            'application_number': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. 202441012345'}),
            'title': forms.TextInput(attrs={'class': 'form-input'}),
            'academic_year': forms.Select(attrs={'class': 'form-select'}),
            'department': forms.Select(attrs={'class': 'form-select'}),
            'lead_inventor': forms.Select(attrs={'class': 'form-select'}),
            'inventors_list': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 2}),
            'filing_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
            'publication_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
            'grant_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
            'patent_office': forms.TextInput(attrs={'class': 'form-input'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'abstract': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 3}),
        }


class StudentProjectForm(forms.ModelForm):
    class Meta:
        model = StudentProject
        fields = [
            'project_code', 'title', 'category', 'academic_year',
            'program', 'scheme', 'guide', 'external_industry_mentor',
            'domain_area', 'abstract', 'target_po_codes'
        ]
        widgets = {
            'project_code': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. PRJ-CSE-2024-01'}),
            'title': forms.TextInput(attrs={'class': 'form-input'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'academic_year': forms.Select(attrs={'class': 'form-select'}),
            'program': forms.Select(attrs={'class': 'form-select'}),
            'scheme': forms.Select(attrs={'class': 'form-select'}),
            'guide': forms.Select(attrs={'class': 'form-select'}),
            'external_industry_mentor': forms.TextInput(attrs={'class': 'form-input'}),
            'domain_area': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. Edge AI / IoT / Healthcare'}),
            'abstract': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 3}),
            'target_po_codes': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'PO1, PO3, PO5, PO9, PO11'}),
        }


class StudentProjectMemberForm(forms.ModelForm):
    class Meta:
        model = StudentProjectMember
        fields = ['student', 'role_in_team']
        widgets = {
            'student': forms.Select(attrs={'class': 'form-select'}),
            'role_in_team': forms.TextInput(attrs={'class': 'form-input'}),
        }


class StudentProjectEvaluationForm(forms.ModelForm):
    class Meta:
        model = StudentProject
        fields = ['status', 'evaluation_score', 'evaluation_remarks']
        widgets = {
            'status': forms.Select(attrs={'class': 'form-select'}),
            'evaluation_score': forms.NumberInput(attrs={'class': 'form-input', 'step': '0.01', 'min': 0, 'max': 100}),
            'evaluation_remarks': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 2}),
        }
