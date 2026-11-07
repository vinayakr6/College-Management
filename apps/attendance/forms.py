from django import forms
from django.utils.translation import gettext_lazy as _
from .models import AttendancePolicy, ClassSession, AttendanceRecord, AttendanceCorrectionRequest, AttendanceStatus, SessionType, SessionStatus


class AttendancePolicyForm(forms.ModelForm):
    class Meta:
        model = AttendancePolicy
        fields = [
            'name', 'scheme', 'effective_from',
            'minimum_percentage_required', 'condonation_percentage_allowed',
            'count_od_as_present', 'is_active'
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. VTU 2022 Scheme Attendance Policy'}),
            'scheme': forms.Select(attrs={'class': 'form-select'}),
            'effective_from': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'minimum_percentage_required': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'condonation_percentage_allowed': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'count_od_as_present': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        min_pct = cleaned_data.get('minimum_percentage_required')
        cond_pct = cleaned_data.get('condonation_percentage_allowed')
        if min_pct and cond_pct and cond_pct > min_pct:
            self.add_error('condonation_percentage_allowed', _("Condonation threshold cannot exceed the minimum required attendance percentage."))
        return cleaned_data


class ClassSessionForm(forms.ModelForm):
    class Meta:
        model = ClassSession
        fields = [
            'course_offering', 'section', 'faculty',
            'session_date', 'time_slot', 'session_type',
            'hours_conducted', 'topic_covered', 'status'
        ]
        widgets = {
            'course_offering': forms.Select(attrs={'class': 'form-select'}),
            'section': forms.Select(attrs={'class': 'form-select'}),
            'faculty': forms.Select(attrs={'class': 'form-select'}),
            'session_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'time_slot': forms.Select(attrs={'class': 'form-select'}),
            'session_type': forms.Select(attrs={'class': 'form-select'}),
            'hours_conducted': forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'max': 6}),
            'topic_covered': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Topics covered or experiment conducted'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
        }


class AttendanceCorrectionRequestForm(forms.ModelForm):
    class Meta:
        model = AttendanceCorrectionRequest
        fields = ['proposed_status', 'reason']
        widgets = {
            'proposed_status': forms.Select(attrs={'class': 'form-select'}),
            'reason': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'State academic or documentary justification for correcting this record.'}),
        }


class AttendanceCorrectionReviewForm(forms.ModelForm):
    class Meta:
        model = AttendanceCorrectionRequest
        fields = ['status', 'review_notes']
        widgets = {
            'status': forms.Select(attrs={'class': 'form-select'}),
            'review_notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Official review decision comments.'}),
        }

    def clean_status(self):
        status = self.cleaned_data.get('status')
        if status not in ['APPROVED', 'REJECTED']:
            raise forms.ValidationError(_("Please select either Approved or Rejected."))
        return status
