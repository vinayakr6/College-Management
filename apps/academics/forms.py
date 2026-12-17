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
            'code', 'title', 'department', 'scheme', 'course_type',
            'is_common_course', 'vtu_stream_scope', 'vtu_category_label',
            'credits', 'lecture_hours', 'tutorial_hours', 'practical_hours',
            'pedagogy_hours', 'exam_hours', 'exam_type',
            'total_cie_marks', 'total_see_marks', 'total_marks',
            'prerequisites', 'syllabus_summary', 'is_active', 'is_withdrawn'
        )
        widgets = {
            'code': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 1BMATEC301'}),
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Course title'}),
            'department': forms.Select(attrs={'class': 'form-control'}),
            'scheme': forms.Select(attrs={'class': 'form-control'}),
            'course_type': forms.Select(attrs={'class': 'form-control'}),
            'is_common_course': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'vtu_stream_scope': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. All Branches / CSE Stream'}),
            'vtu_category_label': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. IPCC / PCC / ASC(IC)'}),
            'credits': forms.NumberInput(attrs={'class': 'form-control'}),
            'lecture_hours': forms.NumberInput(attrs={'class': 'form-control'}),
            'tutorial_hours': forms.NumberInput(attrs={'class': 'form-control'}),
            'practical_hours': forms.NumberInput(attrs={'class': 'form-control'}),
            'pedagogy_hours': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 42+0+28+50=120 TH/S'}),
            'exam_hours': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 03'}),
            'exam_type': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Theory / Practical / Online'}),
            'total_cie_marks': forms.NumberInput(attrs={'class': 'form-control'}),
            'total_see_marks': forms.NumberInput(attrs={'class': 'form-control'}),
            'total_marks': forms.NumberInput(attrs={'class': 'form-control'}),
            'prerequisites': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Leave blank if not specified in VTU PDF'}),
            'syllabus_summary': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_withdrawn': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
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
