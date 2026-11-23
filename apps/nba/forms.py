"""
Forms for NBA Accreditation Cycles, Evidence Readiness, SAR Criterion 3 generation,
and Peer Review workflows.
"""

from django import forms
from django.utils.translation import gettext_lazy as _
from apps.institution.models import Program, AcademicRegulationScheme, AcademicYear, OutcomeFrameworkType
from apps.academics.models import Course
from .models import (
    NBACycle, EvidenceReadinessItem, ReadinessStatus,
    SARDraftSnapshot, SARPeerReview, ReviewAction, SARCriterionType
)


class NBACycleForm(forms.ModelForm):
    class Meta:
        model = NBACycle
        fields = [
            'name', 'program', 'tier', 'scheme',
            'cay_academic_year', 'cay_minus_1', 'cay_minus_2',
            'coordinator', 'status', 'target_submission_date'
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. B.E. CSE NBA Tier-II (2024-2027)'}),
            'program': forms.Select(attrs={'class': 'form-select'}),
            'tier': forms.Select(attrs={'class': 'form-select'}),
            'scheme': forms.Select(attrs={'class': 'form-select'}),
            'cay_academic_year': forms.Select(attrs={'class': 'form-select'}),
            'cay_minus_1': forms.Select(attrs={'class': 'form-select'}),
            'cay_minus_2': forms.Select(attrs={'class': 'form-select'}),
            'coordinator': forms.Select(attrs={'class': 'form-select'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'target_submission_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        cay = cleaned_data.get('cay_academic_year')
        cay1 = cleaned_data.get('cay_minus_1')
        cay2 = cleaned_data.get('cay_minus_2')

        if cay and cay1 and cay == cay1:
            self.add_error('cay_minus_1', _("CAYm1 must be distinct from CAY."))
        if cay1 and cay2 and cay1 == cay2:
            self.add_error('cay_minus_2', _("CAYm2 must be distinct from CAYm1."))
        return cleaned_data


class EvidenceReadinessStatusForm(forms.ModelForm):
    class Meta:
        model = EvidenceReadinessItem
        fields = ['status', 'readiness_score', 'notes']
        widgets = {
            'status': forms.Select(attrs={'class': 'form-select'}),
            'readiness_score': forms.NumberInput(attrs={'class': 'form-input', 'min': 0, 'max': 100}),
            'notes': forms.Textarea(attrs={'class': 'form-textarea', 'rows': 3, 'placeholder': 'Audit verification notes or deficiency remarks...'}),
        }


class SARDraftCreateForm(forms.ModelForm):
    class Meta:
        model = SARDraftSnapshot
        fields = ['title', 'criterion_type']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. SAR Criterion 3 Official Report Draft (CAY 2024-2025)'}),
            'criterion_type': forms.Select(attrs={'class': 'form-select'}),
        }


class SARPeerReviewForm(forms.ModelForm):
    class Meta:
        model = SARPeerReview
        fields = ['action', 'comments']
        widgets = {
            'action': forms.Select(attrs={'class': 'form-select'}),
            'comments': forms.Textarea(attrs={
                'class': 'form-textarea',
                'rows': 4,
                'placeholder': 'Enter formal peer review findings, verification checklist confirmations, or required revisions...'
            }),
        }

    def clean_comments(self):
        comments = self.cleaned_data.get('comments', '').strip()
        if len(comments) < 10:
            raise forms.ValidationError(_("Peer review remarks must be substantive (at least 10 characters)."))
        return comments


class TraceableAttainmentFilterForm(forms.Form):
    program = forms.ModelChoiceField(
        queryset=Program.objects.filter(is_active=True),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select', 'onchange': 'this.form.submit();'})
    )
    scheme = forms.ModelChoiceField(
        queryset=AcademicRegulationScheme.objects.all(),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select', 'onchange': 'this.form.submit();'})
    )
    framework = forms.ChoiceField(
        choices=[('', 'All Outcome Frameworks')] + list(OutcomeFrameworkType.choices),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select', 'onchange': 'this.form.submit();'})
    )
    academic_year = forms.ModelChoiceField(
        queryset=AcademicYear.objects.all(),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select', 'onchange': 'this.form.submit();'})
    )
    course = forms.ModelChoiceField(
        queryset=Course.objects.filter(is_active=True),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select', 'onchange': 'this.form.submit();'})
    )
