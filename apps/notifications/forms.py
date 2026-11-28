"""
Forms for Targeted Notices, Service Requests, Approval Decisions & Filtering.
"""

from django import forms
from .models import Notice, RequestStatus, ServiceRequest


class NoticeForm(forms.ModelForm):
    class Meta:
        model = Notice
        fields = [
            'reference_number', 'title', 'category', 'priority', 'body',
            'audience_role', 'target_department', 'target_program',
            'target_cohort', 'valid_until', 'is_pinned'
        ]
        widgets = {
            'reference_number': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. CIR-2024-ACAD-05'}),
            'title': forms.TextInput(attrs={'class': 'form-input'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'priority': forms.Select(attrs={'class': 'form-select'}),
            'body': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 4}),
            'audience_role': forms.Select(attrs={'class': 'form-select'}),
            'target_department': forms.Select(attrs={'class': 'form-select'}),
            'target_program': forms.Select(attrs={'class': 'form-select'}),
            'target_cohort': forms.Select(attrs={'class': 'form-select'}),
            'valid_until': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
        }


class ServiceRequestForm(forms.ModelForm):
    class Meta:
        model = ServiceRequest
        fields = ['request_type', 'department', 'subject', 'justification', 'needed_by_date', 'assigned_reviewer']
        widgets = {
            'request_type': forms.Select(attrs={'class': 'form-select'}),
            'department': forms.Select(attrs={'class': 'form-select'}),
            'subject': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Short summary of your request'}),
            'justification': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 3, 'placeholder': 'Detailed reason, dates, or institutional reference...'}),
            'needed_by_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
            'assigned_reviewer': forms.Select(attrs={'class': 'form-select'}),
        }


class ServiceRequestDecisionForm(forms.Form):
    status = forms.ChoiceField(
        choices=[
            (RequestStatus.UNDER_REVIEW, 'Mark Under Review'),
            (RequestStatus.HOD_ENDORSED, 'Endorse (Faculty / HOD)'),
            (RequestStatus.APPROVED, 'Approve Request'),
            (RequestStatus.REJECTED, 'Reject Request'),
        ],
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    decision_remarks = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'class': 'form-textarea', 'rows': 2, 'placeholder': 'Reviewer comments (mandatory if rejecting)...'})
    )
