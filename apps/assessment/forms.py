from django import forms
from django.utils.translation import gettext_lazy as _
from .models import AssessmentSchemePolicy, AssessmentComponent, StudentAssessmentMark, TestAggregationRule, ComponentType


class AssessmentSchemePolicyForm(forms.ModelForm):
    class Meta:
        model = AssessmentSchemePolicy
        fields = [
            'name', 'scheme', 'effective_from',
            'max_cie_marks', 'min_cie_passing_marks',
            'test_aggregation_rule', 'max_test_component_marks',
            'max_aat_component_marks', 'version', 'is_active'
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. VTU 2022 Scheme CIE Policy'}),
            'scheme': forms.Select(attrs={'class': 'form-select'}),
            'effective_from': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'max_cie_marks': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'min_cie_passing_marks': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'test_aggregation_rule': forms.Select(attrs={'class': 'form-select'}),
            'max_test_component_marks': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'max_aat_component_marks': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'version': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        max_cie = cleaned_data.get('max_cie_marks')
        min_pass = cleaned_data.get('min_cie_passing_marks')
        test_comp = cleaned_data.get('max_test_component_marks')
        aat_comp = cleaned_data.get('max_aat_component_marks')

        if max_cie and min_pass and min_pass > max_cie:
            self.add_error('min_cie_passing_marks', _("Minimum passing marks cannot exceed maximum CIE marks."))
        if max_cie and test_comp and aat_comp and (test_comp + aat_comp != max_cie):
            self.add_error('max_cie_marks', _("The sum of Test component and AAT component must exactly equal Max CIE marks."))
        return cleaned_data


class AssessmentComponentForm(forms.ModelForm):
    class Meta:
        model = AssessmentComponent
        fields = ['course_offering', 'name', 'component_type', 'max_marks', 'weightage', 'conducted_date', 'is_locked']
        widgets = {
            'course_offering': forms.Select(attrs={'class': 'form-select'}),
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Internal Assessment Test 1 (IA-1)'}),
            'component_type': forms.Select(attrs={'class': 'form-select'}),
            'max_marks': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': 1}),
            'weightage': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': 0.1}),
            'conducted_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'is_locked': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
