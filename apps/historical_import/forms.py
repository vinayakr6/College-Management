import json
import os
from django import forms
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from apps.historical_import.models import (
    ImportBatch, ImportType, ManualHistoricalRecord
)
from apps.historical_import.services.column_mapper import (
    SCHEMA_DEFINITIONS, auto_map_columns
)
from apps.institution.models import (
    AcademicRegulationScheme, Program, AcademicYear
)


class ImportUploadForm(forms.Form):
    title = forms.CharField(
        max_length=255,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'e.g. 2018 Scheme CSE Historical Students Archive'
        }),
        help_text=_("Descriptive name for this historical migration batch")
    )
    import_type = forms.ChoiceField(
        choices=ImportType.choices,
        required=True,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    file = forms.FileField(
        required=True,
        widget=forms.ClearableFileInput(attrs={'class': 'form-control', 'accept': '.csv, .xlsx'}),
        help_text=_("Upload .csv or .xlsx spreadsheet file")
    )
    scheme = forms.ModelChoiceField(
        queryset=AcademicRegulationScheme.objects.all().order_by('-scheme_year'),
        required=False,
        empty_label=_("-- Select VTU Regulation Scheme (Optional default) --"),
        widget=forms.Select(attrs={'class': 'form-select'}),
        help_text=_("Specifies baseline regulation scheme and 11-PO / 12-PO framework")
    )
    program = forms.ModelChoiceField(
        queryset=Program.objects.filter(is_active=True).order_by('code'),
        required=False,
        empty_label=_("-- Select Program (Optional default) --"),
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    academic_year = forms.ModelChoiceField(
        queryset=AcademicYear.objects.all().order_by('-start_date'),
        required=False,
        empty_label=_("-- Select Academic Year (Optional default) --"),
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    notes = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'Provenance details, legacy archives origin, institutional memos...'
        }),
        help_text=_("Provenance notes and origin details for institutional audit trail")
    )

    def clean_file(self):
        f = self.cleaned_data.get('file')
        if not f:
            raise ValidationError("File is required.")
        ext = os.path.splitext(f.name)[1].lower()
        if ext not in ('.csv', '.xlsx'):
            raise ValidationError("Only .csv and .xlsx files are supported.")
        return f


class ColumnMappingForm(forms.Form):
    """
    Dynamically generates dropdown selectors for each schema field
    so the administrator can map file headers to target entity attributes.
    """
    def __init__(self, *args, import_type=None, file_headers=None, initial_mapping=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.import_type = import_type
        self.file_headers = file_headers or []

        schema = SCHEMA_DEFINITIONS.get(import_type, {}).get('fields', {})
        header_choices = [('', '-- Do not map / Not in file --')] + [(h, h) for h in self.file_headers]

        # Compute auto-mapping if initial_mapping not provided
        suggested = initial_mapping or auto_map_columns(import_type, self.file_headers)

        for field_name, meta in schema.items():
            req_label = " *" if meta.get('required') else ""
            self.fields[field_name] = forms.ChoiceField(
                choices=header_choices,
                required=meta.get('required', False),
                initial=suggested.get(field_name, ''),
                label=f"{meta['label']}{req_label}",
                widget=forms.Select(attrs={'class': 'form-select'})
            )


class BatchCommitForm(forms.Form):
    allow_partial = forms.BooleanField(
        required=False,
        initial=True,
        label=_("Allow Safe Partial Commit (Skip duplicate and error rows, committing only valid rows)"),
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    confirmation = forms.BooleanField(
        required=True,
        label=_("I confirm that I have verified the dry-run results and authorize importing these records into the institutional database."),
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )


class ManualHistoricalRecordForm(forms.ModelForm):
    json_payload = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control font-monospace',
            'rows': 6,
            'placeholder': '{\n  "usn": "1VA18CS099",\n  "first_name": "Ramesh",\n  "quota": "LATERAL"\n}'
        }),
        help_text=_("JSON attributes of the exceptional historical entity"),
        required=True
    )

    class Meta:
        model = ManualHistoricalRecord
        fields = [
            'record_type', 'entity_identifier', 'title',
            'scheme', 'academic_year', 'justification'
        ]
        widgets = {
            'record_type': forms.Select(attrs={'class': 'form-select'}),
            'entity_identifier': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 1VA18CS099'}),
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Lateral Entry Admission Exemption'}),
            'scheme': forms.Select(attrs={'class': 'form-select'}),
            'academic_year': forms.Select(attrs={'class': 'form-select'}),
            'justification': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Official rationale for manual entry...'}),
        }

    def clean_json_payload(self):
        data_str = self.cleaned_data.get('json_payload')
        try:
            parsed = json.loads(data_str)
            if not isinstance(parsed, dict):
                raise ValidationError("Payload must be a JSON object (key-value dictionary).")
            return parsed
        except json.JSONDecodeError as e:
            raise ValidationError(f"Invalid JSON format: {str(e)}")

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.payload = self.cleaned_data['json_payload']
        if commit:
            instance.save()
        return instance
