"""
Forms for curriculum and course management.
"""

from django import forms
from .models import Course, CourseOffering
from apps.institution.models import Department, AcademicRegulationScheme, AcademicYear, Semester, Section


class CourseForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = (
            'code', 'title', 'department', 'scheme', 'course_type', 'credits',
            'lecture_hours', 'tutorial_hours', 'practical_hours',
            'total_cie_marks', 'total_see_marks', 'total_marks',
            'syllabus_summary', 'is_active'
        )
        widgets = {
            'code': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 22CS51'}),
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Course title'}),
            'department': forms.Select(attrs={'class': 'form-control'}),
            'scheme': forms.Select(attrs={'class': 'form-control'}),
            'course_type': forms.Select(attrs={'class': 'form-control'}),
            'credits': forms.NumberInput(attrs={'class': 'form-control'}),
            'lecture_hours': forms.NumberInput(attrs={'class': 'form-control'}),
            'tutorial_hours': forms.NumberInput(attrs={'class': 'form-control'}),
            'practical_hours': forms.NumberInput(attrs={'class': 'form-control'}),
            'total_cie_marks': forms.NumberInput(attrs={'class': 'form-control'}),
            'total_see_marks': forms.NumberInput(attrs={'class': 'form-control'}),
            'total_marks': forms.NumberInput(attrs={'class': 'form-control'}),
            'syllabus_summary': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class CourseOfferingForm(forms.ModelForm):
    class Meta:
        model = CourseOffering
        fields = ('course', 'academic_year', 'semester', 'section', 'is_active')
        widgets = {
            'course': forms.Select(attrs={'class': 'form-control'}),
            'academic_year': forms.Select(attrs={'class': 'form-control'}),
            'semester': forms.Select(attrs={'class': 'form-control'}),
            'section': forms.Select(attrs={'class': 'form-control'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
