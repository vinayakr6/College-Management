"""
URLs for student records, enrollment, and CSV operations.
"""

from django.urls import path
from . import views

app_name = 'students'

urlpatterns = [
    path('', views.StudentListView.as_view(), name='student_list'),
    path('new/', views.StudentCreateView.as_view(), name='student_create'),
    path('<int:pk>/', views.StudentDetailView.as_view(), name='student_detail'),
    path('<int:pk>/edit/', views.StudentUpdateView.as_view(), name='student_update'),
    path('enroll/', views.StudentCourseEnrollmentCreateView.as_view(), name='enrollment_create'),
    path('export/csv/', views.StudentExportCSVView.as_view(), name='student_export_csv'),
    path('import/csv/', views.StudentImportCSVView.as_view(), name='student_import_csv'),
]
