"""
URLs for curriculum and course catalogue.
"""

from django.urls import path
from . import views

app_name = 'academics'

urlpatterns = [
    path('curriculum/', views.CurriculumExplorerView.as_view(), name='curriculum_explorer'),
    path('courses/', views.CourseListView.as_view(), name='course_list'),
    path('courses/new/', views.CourseCreateView.as_view(), name='course_create'),
    path('courses/<int:pk>/', views.CourseDetailView.as_view(), name='course_detail'),
    path('courses/<int:pk>/edit/', views.CourseUpdateView.as_view(), name='course_update'),

    path('offerings/', views.CourseOfferingListView.as_view(), name='offering_list'),
    path('offerings/new/', views.CourseOfferingCreateView.as_view(), name='offering_create'),
]
