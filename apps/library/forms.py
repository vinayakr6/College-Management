"""
Forms for Library Resources, Book Circulation, Laboratories,
Asset Inventory, Maintenance Logs, and Lab Utilization.
"""

from django import forms
from .models import (
    AssetItem, AssetMaintenanceLog, BookCirculation,
    LabUtilizationLog, Laboratory, LibraryResource
)


class LibraryResourceForm(forms.ModelForm):
    class Meta:
        model = LibraryResource
        fields = [
            'accession_number', 'title', 'authors', 'publisher', 'isbn_issn',
            'category', 'department', 'shelf_location', 'total_copies',
            'available_copies', 'unit_cost_inr', 'is_active'
        ]
        widgets = {
            'accession_number': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. LIB-CSE-101'}),
            'title': forms.TextInput(attrs={'class': 'form-input'}),
            'authors': forms.TextInput(attrs={'class': 'form-input'}),
            'publisher': forms.TextInput(attrs={'class': 'form-input'}),
            'isbn_issn': forms.TextInput(attrs={'class': 'form-input'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'department': forms.Select(attrs={'class': 'form-select'}),
            'shelf_location': forms.TextInput(attrs={'class': 'form-input'}),
            'total_copies': forms.NumberInput(attrs={'class': 'form-input', 'min': 1}),
            'available_copies': forms.NumberInput(attrs={'class': 'form-input', 'min': 0}),
            'unit_cost_inr': forms.NumberInput(attrs={'class': 'form-input', 'step': '0.01'}),
        }


class IssueBookForm(forms.Form):
    from django.contrib.auth.models import User
    resource = forms.ModelChoiceField(
        queryset=LibraryResource.objects.filter(is_active=True, available_copies__gt=0),
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    borrower = forms.ModelChoiceField(
        queryset=User.objects.filter(is_active=True).order_by('username'),
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    due_date = forms.DateField(widget=forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}))
    remarks = forms.CharField(
        max_length=255, required=False,
        widget=forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Semester reference or notes'})
    )


class LaboratoryForm(forms.ModelForm):
    class Meta:
        model = Laboratory
        fields = [
            'lab_code', 'name', 'department', 'room_number', 'seating_capacity',
            'in_charge', 'safety_compliance_status', 'last_safety_audit_date',
            'safety_notes', 'is_active'
        ]
        widgets = {
            'lab_code': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. LAB-CSE-AI'}),
            'name': forms.TextInput(attrs={'class': 'form-input'}),
            'department': forms.Select(attrs={'class': 'form-select'}),
            'room_number': forms.TextInput(attrs={'class': 'form-input'}),
            'seating_capacity': forms.NumberInput(attrs={'class': 'form-input', 'min': 1}),
            'in_charge': forms.Select(attrs={'class': 'form-select'}),
            'safety_compliance_status': forms.Select(attrs={'class': 'form-select'}),
            'last_safety_audit_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
            'safety_notes': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 2}),
        }


class AssetItemForm(forms.ModelForm):
    class Meta:
        model = AssetItem
        fields = [
            'asset_tag', 'name', 'category', 'laboratory', 'department',
            'custodian', 'serial_number', 'purchase_date', 'purchase_cost_inr',
            'warranty_expiry_date', 'condition', 'quantity', 'specifications'
        ]
        widgets = {
            'asset_tag': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. AST-CSE-2024-01'}),
            'name': forms.TextInput(attrs={'class': 'form-input'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'laboratory': forms.Select(attrs={'class': 'form-select'}),
            'department': forms.Select(attrs={'class': 'form-select'}),
            'custodian': forms.Select(attrs={'class': 'form-select'}),
            'serial_number': forms.TextInput(attrs={'class': 'form-input'}),
            'purchase_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
            'purchase_cost_inr': forms.NumberInput(attrs={'class': 'form-input', 'step': '0.01'}),
            'warranty_expiry_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
            'condition': forms.Select(attrs={'class': 'form-select'}),
            'quantity': forms.NumberInput(attrs={'class': 'form-input', 'min': 1}),
            'specifications': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 2}),
        }


class AssetMaintenanceForm(forms.ModelForm):
    class Meta:
        model = AssetMaintenanceLog
        fields = [
            'asset', 'maintenance_type', 'reported_date', 'completed_date',
            'performed_by', 'cost_inr', 'issue_or_scope', 'resolution_notes', 'status'
        ]
        widgets = {
            'asset': forms.Select(attrs={'class': 'form-select'}),
            'maintenance_type': forms.Select(attrs={'class': 'form-select'}),
            'reported_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
            'completed_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
            'performed_by': forms.TextInput(attrs={'class': 'form-input'}),
            'cost_inr': forms.NumberInput(attrs={'class': 'form-input', 'step': '0.01'}),
            'issue_or_scope': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 2}),
            'resolution_notes': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 2}),
            'status': forms.Select(attrs={'class': 'form-select'}),
        }


class LabUtilizationForm(forms.ModelForm):
    class Meta:
        model = LabUtilizationLog
        fields = ['session_date', 'hours_used', 'student_count', 'activity_description', 'safety_briefing_confirmed']
        widgets = {
            'session_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
            'hours_used': forms.NumberInput(attrs={'class': 'form-input', 'step': '0.5'}),
            'student_count': forms.NumberInput(attrs={'class': 'form-input', 'min': 0}),
            'activity_description': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. Sem 5 Machine Learning Lab Batch B'}),
        }
