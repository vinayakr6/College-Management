"""
Forms for student profiles, course enrollment, and safe CSV import.
"""

from django import forms
from django.contrib.auth.models import User
from .models import StudentProfile, StudentCourseEnrollment, AdmissionQuota, EnrollmentStatus, EnrollmentType
from apps.institution.models import Program, Cohort, Section
from apps.academics.models import CourseOffering
from apps.accounts.models import Role


class StudentProfileForm(forms.ModelForm):
    username = forms.CharField(max_length=150, widget=forms.TextInput(attrs={'class': 'form-control'}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={'class': 'form-control'}))
    first_name = forms.CharField(max_length=150, widget=forms.TextInput(attrs={'class': 'form-control'}))
    last_name = forms.CharField(max_length=150, widget=forms.TextInput(attrs={'class': 'form-control'}))
    initial_password = forms.CharField(
        required=False,
        widget=forms.PasswordInput(attrs={'class': 'form-control'}),
        help_text="Required when creating new student account. Defaults to CollegeAdmin@2026 if blank."
    )

    class Meta:
        model = StudentProfile
        fields = (
            'usn', 'program', 'cohort', 'current_section', 'admission_quota',
            'admission_date', 'enrollment_status', 'parent_name', 'parent_phone',
            'blood_group'
        )
        widgets = {
            'usn': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 1VA22CS045'}),
            'program': forms.Select(attrs={'class': 'form-control'}),
            'cohort': forms.Select(attrs={'class': 'form-control'}),
            'current_section': forms.Select(attrs={'class': 'form-control'}),
            'admission_quota': forms.Select(attrs={'class': 'form-control'}),
            'admission_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'enrollment_status': forms.Select(attrs={'class': 'form-control'}),
            'parent_name': forms.TextInput(attrs={'class': 'form-control'}),
            'parent_phone': forms.TextInput(attrs={'class': 'form-control'}),
            'blood_group': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. O+'}),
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
            user.profile.role = Role.STUDENT
            user.profile.employee_or_usn = profile.usn
            user.profile.department = profile.program.department
            user.profile.department_name = profile.program.department.name
            user.profile.save()
            profile.user = user
        else:
            u = profile.user
            u.email = self.cleaned_data['email']
            u.first_name = self.cleaned_data['first_name']
            u.last_name = self.cleaned_data['last_name']
            u.save()
            u.profile.department = profile.program.department
            u.profile.save()

        if commit:
            profile.save()
        return profile


class StudentCourseEnrollmentForm(forms.ModelForm):
    class Meta:
        model = StudentCourseEnrollment
        fields = ('student', 'course_offering', 'enrollment_type', 'is_active')
        widgets = {
            'student': forms.Select(attrs={'class': 'form-control'}),
            'course_offering': forms.Select(attrs={'class': 'form-control'}),
            'enrollment_type': forms.Select(attrs={'class': 'form-control'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class StudentCSVImportForm(forms.Form):
    csv_file = forms.FileField(
        label="Select CSV File",
        widget=forms.FileInput(attrs={'class': 'form-control', 'accept': '.csv'})
    )
    dry_run = forms.BooleanField(
        required=False,
        initial=True,
        label="Dry-run preview mode (validates records and reports issues without writing to database)",
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
