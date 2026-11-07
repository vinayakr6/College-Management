"""
Forms for faculty profiles and teaching workload assignments.
"""

from django import forms
from django.contrib.auth.models import User
from .models import FacultyProfile, FacultyCourseAssignment, FacultyDesignation, AssignmentRole
from apps.institution.models import Department
from apps.academics.models import CourseOffering
from apps.accounts.models import Role


class FacultyProfileForm(forms.ModelForm):
    # User fields for creating/editing faculty
    username = forms.CharField(max_length=150, widget=forms.TextInput(attrs={'class': 'form-control'}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={'class': 'form-control'}))
    first_name = forms.CharField(max_length=150, widget=forms.TextInput(attrs={'class': 'form-control'}))
    last_name = forms.CharField(max_length=150, widget=forms.TextInput(attrs={'class': 'form-control'}))
    initial_password = forms.CharField(
        required=False,
        widget=forms.PasswordInput(attrs={'class': 'form-control'}),
        help_text="Required when creating new user account. Defaults to CollegeAdmin@2026 if blank."
    )

    class Meta:
        model = FacultyProfile
        fields = (
            'employee_id', 'department', 'designation', 'qualification',
            'date_of_joining', 'specialization', 'is_hod', 'is_active'
        )
        widgets = {
            'employee_id': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. EMP-CSE-012'}),
            'department': forms.Select(attrs={'class': 'form-control'}),
            'designation': forms.Select(attrs={'class': 'form-control'}),
            'qualification': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Ph.D. in CSE'}),
            'date_of_joining': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'specialization': forms.TextInput(attrs={'class': 'form-control'}),
            'is_hod': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk and self.instance.user:
            u = self.instance.user
            self.fields['username'].initial = u.username
            self.fields['email'].initial = u.email
            self.fields['first_name'].initial = u.first_name
            self.fields['last_name'].initial = u.last_name
            self.fields['username'].disabled = True

    def save(self, commit=True):
        profile = super().save(commit=False)
        if not profile.user_id:
            username = self.cleaned_data['username']
            password = self.cleaned_data.get('initial_password') or 'CollegeAdmin@2026'
            user = User.objects.create_user(
                username=username,
                email=self.cleaned_data['email'],
                password=password,
                first_name=self.cleaned_data['first_name'],
                last_name=self.cleaned_data['last_name']
            )
            user.profile.role = Role.HOD if profile.is_hod else Role.FACULTY
            user.profile.department = profile.department
            user.profile.employee_or_usn = profile.employee_id
            user.profile.save()
            profile.user = user
        else:
            u = profile.user
            u.email = self.cleaned_data['email']
            u.first_name = self.cleaned_data['first_name']
            u.last_name = self.cleaned_data['last_name']
            u.save()
            u.profile.role = Role.HOD if profile.is_hod else Role.FACULTY
            u.profile.department = profile.department
            u.profile.save()

        if commit:
            profile.save()
        return profile


class FacultyCourseAssignmentForm(forms.ModelForm):
    class Meta:
        model = FacultyCourseAssignment
        fields = ('faculty', 'course_offering', 'role', 'weekly_hours', 'is_approved_by_hod')
        widgets = {
            'faculty': forms.Select(attrs={'class': 'form-control'}),
            'course_offering': forms.Select(attrs={'class': 'form-control'}),
            'role': forms.Select(attrs={'class': 'form-control'}),
            'weekly_hours': forms.NumberInput(attrs={'class': 'form-control'}),
            'is_approved_by_hod': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
