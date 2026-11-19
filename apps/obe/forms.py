from django import forms
from django.utils.translation import gettext_lazy as _
from .models import (
    ProgramEducationalObjective, ProgramSpecificOutcome, ProgramOutcome,
    CourseOutcome, COPOMapping, OBEAttainmentPolicy, NBAEvidenceRecord,
    BloomTaxonomyLevel, MappingLevel
)


class PEOForm(forms.ModelForm):
    class Meta:
        model = ProgramEducationalObjective
        fields = ['program', 'code', 'title', 'description', 'order', 'is_active']
        widgets = {
            'program': forms.Select(attrs={'class': 'form-select'}),
            'code': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. PEO1'}),
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Professional Engineering Core'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Enter comprehensive PEO description'}),
            'order': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class PSOForm(forms.ModelForm):
    class Meta:
        model = ProgramSpecificOutcome
        fields = ['program', 'code', 'title', 'description', 'order', 'is_active']
        widgets = {
            'program': forms.Select(attrs={'class': 'form-select'}),
            'code': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. PSO1'}),
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Advanced Systems & Cloud Architecture'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Enter comprehensive PSO description'}),
            'order': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class ProgramOutcomeForm(forms.ModelForm):
    class Meta:
        model = ProgramOutcome
        fields = ['framework_type', 'scheme', 'code', 'number', 'title', 'description']
        widgets = {
            'framework_type': forms.Select(attrs={'class': 'form-select'}),
            'scheme': forms.Select(attrs={'class': 'form-select'}),
            'code': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. PO1'}),
            'number': forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'max': 12}),
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Engineering Knowledge'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
        }


class CourseOutcomeForm(forms.ModelForm):
    class Meta:
        model = CourseOutcome
        fields = ['course', 'code', 'number', 'statement', 'bloom_level', 'target_percentage', 'target_level', 'is_active']
        widgets = {
            'course': forms.Select(attrs={'class': 'form-select'}),
            'code': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. CO1'}),
            'number': forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'max': 10}),
            'statement': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Explain fundamental concepts of OSI and TCP/IP protocol architectures.'}),
            'bloom_level': forms.Select(attrs={'class': 'form-select'}),
            'target_percentage': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'target_level': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': 0, 'max': 3}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class COPOMappingForm(forms.ModelForm):
    class Meta:
        model = COPOMapping
        fields = ['course_outcome', 'program_outcome', 'program_specific_outcome', 'correlation_level', 'justification']
        widgets = {
            'course_outcome': forms.Select(attrs={'class': 'form-select'}),
            'program_outcome': forms.Select(attrs={'class': 'form-select'}),
            'program_specific_outcome': forms.Select(attrs={'class': 'form-select'}),
            'correlation_level': forms.Select(attrs={'class': 'form-select'}),
            'justification': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'State specific topics/experiments demonstrating this mapping'}),
        }


class OBEAttainmentPolicyForm(forms.ModelForm):
    class Meta:
        model = OBEAttainmentPolicy
        fields = [
            'name', 'scheme', 'version', 'direct_weight', 'indirect_weight',
            'cie_direct_weight', 'see_direct_weight',
            'level1_threshold_pct', 'level2_threshold_pct', 'level3_threshold_pct',
            'is_active'
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. VTU 2022 Scheme Attainment Policy'}),
            'scheme': forms.Select(attrs={'class': 'form-select'}),
            'version': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'direct_weight': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'indirect_weight': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'cie_direct_weight': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'see_direct_weight': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'level1_threshold_pct': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'level2_threshold_pct': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'level3_threshold_pct': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class NBAEvidenceRecordForm(forms.ModelForm):
    class Meta:
        model = NBAEvidenceRecord
        fields = [
            'criterion_number', 'sub_criterion', 'program', 'scheme', 'cohort',
            'course_offering', 'title', 'description', 'document_url'
        ]
        widgets = {
            'criterion_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Criterion 3: Course Outcomes and Program Outcomes'}),
            'sub_criterion': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 3.1.2 Record of Course Outcome Attainment'}),
            'program': forms.Select(attrs={'class': 'form-select'}),
            'scheme': forms.Select(attrs={'class': 'form-select'}),
            'cohort': forms.Select(attrs={'class': 'form-select'}),
            'course_offering': forms.Select(attrs={'class': 'form-select'}),
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Verified Course File & CO-PO Attainment for 22CS52'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'document_url': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. https://internal.college.edu/obe/evidence/22CS52.pdf or File Vault ID'}),
        }


class NBAEvidenceReviewForm(forms.ModelForm):
    class Meta:
        model = NBAEvidenceRecord
        fields = ['status', 'review_remarks']
        widgets = {
            'status': forms.Select(attrs={'class': 'form-select'}),
            'review_remarks': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Enter review observations and verification verdict for SAR Criterion file.'}),
        }
