"""
Forms for user management and role assignment.
"""

from django import forms
from django.contrib.auth.models import User
from apps.accounts.models import UserProfile, Role
from apps.accounts.module_access import MODULE_CHOICES
from apps.institution.models import Department


class UserCreateForm(forms.ModelForm):
    role = forms.ChoiceField(
        choices=Role.choices,
        initial=Role.STUDENT,
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    employee_or_usn = forms.CharField(
        max_length=50,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 1VA22CS001 or EMP-CSE-01'})
    )
    department = forms.ModelChoiceField(
        queryset=Department.objects.filter(is_active=True),
        required=False,
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    phone = forms.CharField(
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control'}),
        help_text="Set initial password for this user."
    )

    class Meta:
        model = User
        fields = ('username', 'email', 'first_name', 'last_name', 'password')
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
        }

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
            profile = user.profile
            profile.role = self.cleaned_data['role']
            profile.employee_or_usn = self.cleaned_data['employee_or_usn']
            profile.department = self.cleaned_data['department']
            if profile.department:
                profile.department_name = profile.department.name
            profile.phone = self.cleaned_data['phone']
            profile.save()
        return user


class UserUpdateForm(forms.ModelForm):
    role = forms.ChoiceField(
        choices=Role.choices,
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    employee_or_usn = forms.CharField(
        max_length=50,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    department = forms.ModelChoiceField(
        queryset=Department.objects.filter(is_active=True),
        required=False,
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    phone = forms.CharField(
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    is_active_in_college = forms.BooleanField(
        required=False,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    granted_modules = forms.MultipleChoiceField(
        choices=MODULE_CHOICES,
        required=False,
        widget=forms.CheckboxSelectMultiple()
    )
    revoked_modules = forms.MultipleChoiceField(
        choices=MODULE_CHOICES,
        required=False,
        widget=forms.CheckboxSelectMultiple()
    )

    class Meta:
        model = User
        fields = ('email', 'first_name', 'last_name')
        widgets = {
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and hasattr(self.instance, 'profile'):
            profile = self.instance.profile
            self.fields['role'].initial = profile.role
            self.fields['employee_or_usn'].initial = profile.employee_or_usn
            self.fields['department'].initial = profile.department
            self.fields['phone'].initial = profile.phone
            self.fields['is_active_in_college'].initial = profile.is_active_in_college
            self.fields['granted_modules'].initial = profile.granted_modules or []
            self.fields['revoked_modules'].initial = profile.revoked_modules or []

    def save(self, commit=True):
        user = super().save(commit=commit)
        if hasattr(user, 'profile'):
            profile = user.profile
            profile.role = self.cleaned_data['role']
            profile.employee_or_usn = self.cleaned_data['employee_or_usn']
            profile.department = self.cleaned_data['department']
            if profile.department:
                profile.department_name = profile.department.name
            profile.phone = self.cleaned_data['phone']
            profile.is_active_in_college = self.cleaned_data['is_active_in_college']
            profile.granted_modules = list(self.cleaned_data.get('granted_modules') or [])
            profile.revoked_modules = list(self.cleaned_data.get('revoked_modules') or [])
            profile.save()
        return user
