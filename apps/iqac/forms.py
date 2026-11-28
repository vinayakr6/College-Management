"""
Forms for IQAC Committees, Members, Meetings, Action Items,
Academic Events/FDPs, Participations, Quality Initiatives, and Annual Reports.
"""

from django import forms
from django.utils.translation import gettext_lazy as _
from .models import (
    Committee, CommitteeMember, CommitteeMeeting, MeetingStatus,
    MeetingActionItem, ActionItemStatus,
    AcademicEvent, EventParticipation,
    QualityInitiative, IQACAnnualReport
)


class CommitteeForm(forms.ModelForm):
    class Meta:
        model = Committee
        fields = [
            'code', 'name', 'committee_type', 'department', 'academic_year',
            'chairperson', 'convener', 'mandate', 'is_active'
        ]
        widgets = {
            'code': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. IQAC-CENTRAL or PAC-CSE'}),
            'name': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. Internal Quality Assurance Cell (IQAC)'}),
            'committee_type': forms.Select(attrs={'class': 'form-select'}),
            'department': forms.Select(attrs={'class': 'form-select'}),
            'academic_year': forms.Select(attrs={'class': 'form-select'}),
            'chairperson': forms.Select(attrs={'class': 'form-select'}),
            'convener': forms.Select(attrs={'class': 'form-select'}),
            'mandate': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 3}),
        }


class CommitteeMemberForm(forms.ModelForm):
    class Meta:
        model = CommitteeMember
        fields = ['user', 'external_name', 'designation_affiliation', 'role_in_committee', 'appointed_date', 'is_active']
        widgets = {
            'user': forms.Select(attrs={'class': 'form-select'}),
            'external_name': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'External member full name (if no ERP login)'}),
            'designation_affiliation': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. Senior Architect, Infosys / Professor, CSE'}),
            'role_in_committee': forms.Select(attrs={'class': 'form-select'}),
            'appointed_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
        }


class CommitteeMeetingForm(forms.ModelForm):
    class Meta:
        model = CommitteeMeeting
        fields = [
            'committee', 'meeting_number', 'title', 'meeting_date', 'start_time',
            'venue', 'agenda', 'attendees_present', 'minutes_of_meeting', 'resolutions', 'linked_evidence'
        ]
        widgets = {
            'committee': forms.Select(attrs={'class': 'form-select'}),
            'meeting_number': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. IQAC-2024-M02'}),
            'title': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. Q2 Attainment & Readiness Audit Review'}),
            'meeting_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
            'start_time': forms.TimeInput(attrs={'class': 'form-input', 'type': 'time'}),
            'venue': forms.TextInput(attrs={'class': 'form-input'}),
            'agenda': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 3}),
            'attendees_present': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 2}),
            'minutes_of_meeting': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 4}),
            'resolutions': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 3}),
            'linked_evidence': forms.Select(attrs={'class': 'form-select'}),
        }


class MeetingActionItemForm(forms.ModelForm):
    class Meta:
        model = MeetingActionItem
        fields = ['description', 'assigned_to', 'target_date']
        widgets = {
            'description': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 2, 'placeholder': 'Actionable task from meeting resolution...'}),
            'assigned_to': forms.Select(attrs={'class': 'form-select'}),
            'target_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
        }


class ActionItemStatusForm(forms.ModelForm):
    class Meta:
        model = MeetingActionItem
        fields = ['status', 'completion_notes']
        widgets = {
            'status': forms.Select(attrs={'class': 'form-select'}),
            'completion_notes': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 2, 'placeholder': 'Evidence or summary of completed work...'}),
        }


class AcademicEventForm(forms.ModelForm):
    class Meta:
        model = AcademicEvent
        fields = [
            'title', 'category', 'academic_year', 'organizing_department',
            'organizing_committee', 'coordinator', 'resource_person',
            'start_date', 'end_date', 'venue', 'objectives',
            'outcomes_summary', 'target_po_codes', 'nba_criterion_hint',
            'linked_evidence', 'status'
        ]
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. 5-Day FDP on Outcome-Based Education & NBA SAR'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'academic_year': forms.Select(attrs={'class': 'form-select'}),
            'organizing_department': forms.Select(attrs={'class': 'form-select'}),
            'organizing_committee': forms.Select(attrs={'class': 'form-select'}),
            'coordinator': forms.Select(attrs={'class': 'form-select'}),
            'resource_person': forms.TextInput(attrs={'class': 'form-input'}),
            'start_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
            'end_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
            'venue': forms.TextInput(attrs={'class': 'form-input'}),
            'objectives': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 3}),
            'outcomes_summary': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 3}),
            'target_po_codes': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. PO5, PO9, PO11'}),
            'nba_criterion_hint': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. Criterion 5 (Faculty Contributions)'}),
            'linked_evidence': forms.Select(attrs={'class': 'form-select'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
        }


class EventParticipationForm(forms.ModelForm):
    class Meta:
        model = EventParticipation
        fields = [
            'user', 'participant_name', 'participant_type', 'identifier',
            'role', 'attended', 'certificate_issued', 'feedback_rating', 'feedback_remarks'
        ]
        widgets = {
            'user': forms.Select(attrs={'class': 'form-select'}),
            'participant_name': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Full Name'}),
            'participant_type': forms.Select(attrs={'class': 'form-select'}),
            'identifier': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'USN / Employee ID / Organization'}),
            'role': forms.Select(attrs={'class': 'form-select'}),
            'feedback_rating': forms.NumberInput(attrs={'class': 'form-input', 'min': 1, 'max': 5}),
            'feedback_remarks': forms.TextInput(attrs={'class': 'form-input'}),
        }


class QualityInitiativeForm(forms.ModelForm):
    class Meta:
        model = QualityInitiative
        fields = [
            'title', 'academic_year', 'committee', 'department', 'category',
            'problem_statement', 'action_plan', 'impact_evidence',
            'linked_evidence', 'lead_owner', 'status', 'start_date', 'completion_date'
        ]
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. Peer-Reviewed Question Paper Quality Audit'}),
            'academic_year': forms.Select(attrs={'class': 'form-select'}),
            'committee': forms.Select(attrs={'class': 'form-select'}),
            'department': forms.Select(attrs={'class': 'form-select'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'problem_statement': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 3}),
            'action_plan': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 3}),
            'impact_evidence': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 3}),
            'linked_evidence': forms.Select(attrs={'class': 'form-select'}),
            'lead_owner': forms.Select(attrs={'class': 'form-select'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'start_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
            'completion_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
        }


class IQACAnnualReportGenerateForm(forms.Form):
    from apps.institution.models import AcademicYear
    academic_year = forms.ModelChoiceField(
        queryset=AcademicYear.objects.all(),
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    title = forms.CharField(
        max_length=255,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Optional custom report title'})
    )
    executive_narrative = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'class': 'form-textarea', 'rows': 3, 'placeholder': 'IQAC & Principal executive narrative and quality roadmap...'})
    )
