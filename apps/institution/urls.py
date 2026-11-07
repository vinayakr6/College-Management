"""
URL configuration for institutional hierarchy, regulation schemes, and cohorts.
"""

from django.urls import path
from . import views

app_name = 'institution'

urlpatterns = [
    # Departments & Programs
    path('departments/', views.DepartmentListView.as_view(), name='department_list'),
    path('departments/<int:pk>/', views.DepartmentDetailView.as_view(), name='department_detail'),
    path('programs/', views.ProgramListView.as_view(), name='program_list'),

    # Regulation Schemes (11-PO / 12-PO)
    path('schemes/', views.SchemeListView.as_view(), name='scheme_list'),
    path('schemes/new/', views.SchemeCreateView.as_view(), name='scheme_create'),
    path('schemes/<int:pk>/', views.SchemeDetailView.as_view(), name='scheme_detail'),
    path('schemes/<int:pk>/edit/', views.SchemeUpdateView.as_view(), name='scheme_update'),
    path('schemes/<int:pk>/verify/', views.SchemeVerifyView.as_view(), name='scheme_verify'),

    # Cohorts (Batches)
    path('cohorts/', views.CohortListView.as_view(), name='cohort_list'),
    path('cohorts/new/', views.CohortCreateView.as_view(), name='cohort_create'),
    path('cohorts/<int:pk>/', views.CohortDetailView.as_view(), name='cohort_detail'),
]
