"""
URLs for faculty profiles and teaching assignments.
"""

from django.urls import path
from . import views

app_name = 'faculty'

urlpatterns = [
    path('', views.FacultyListView.as_view(), name='faculty_list'),
    path('new/', views.FacultyCreateView.as_view(), name='faculty_create'),
    path('<int:pk>/', views.FacultyDetailView.as_view(), name='faculty_detail'),
    path('<int:pk>/edit/', views.FacultyUpdateView.as_view(), name='faculty_update'),
    path('assign/', views.FacultyAssignmentCreateView.as_view(), name='assignment_create'),
    path('export/csv/', views.FacultyExportCSVView.as_view(), name='faculty_export_csv'),
]
