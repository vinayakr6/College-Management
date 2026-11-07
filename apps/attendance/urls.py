from django.urls import path
from . import views

app_name = 'attendance'

urlpatterns = [
    # Dashboard & Sessions
    path('', views.FacultyAttendanceDashboardView.as_view(), name='dashboard'),
    path('take/', views.TakeAttendanceView.as_view(), name='take_attendance'),
    path('sessions/', views.ClassSessionListView.as_view(), name='session_list'),
    path('sessions/<int:pk>/', views.ClassSessionDetailView.as_view(), name='session_detail'),

    # Student personal attendance register
    path('student/', views.StudentAttendanceRegisterView.as_view(), name='student_attendance'),

    # Reports
    path('shortage-report/', views.AttendanceShortageReportView.as_view(), name='shortage_report'),

    # Corrections Workflow
    path('record/<int:record_id>/correct/', views.AttendanceCorrectionRequestCreateView.as_view(), name='request_correction'),
    path('corrections/', views.AttendanceCorrectionRequestListView.as_view(), name='correction_list'),
    path('corrections/<int:pk>/review/', views.AttendanceCorrectionReviewView.as_view(), name='correction_review'),

    # Policies
    path('policies/', views.AttendancePolicyListView.as_view(), name='policy_list'),
    path('policies/add/', views.AttendancePolicyCreateView.as_view(), name='policy_add'),
    path('policies/<int:pk>/edit/', views.AttendancePolicyUpdateView.as_view(), name='policy_edit'),
]
