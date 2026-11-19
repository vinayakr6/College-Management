from django.urls import path
from . import views

app_name = 'assessment'

urlpatterns = [
    # CIE Workspace
    path('', views.FacultyCIEWorkspaceView.as_view(), name='workspace'),
    path('course/<int:offering_id>/', views.CourseComponentsListView.as_view(), name='component_list'),
    path('course/<int:offering_id>/add/', views.AssessmentComponentCreateView.as_view(), name='component_add'),
    path('component/<int:pk>/edit/', views.AssessmentComponentUpdateView.as_view(), name='component_edit'),
    path('component/<int:pk>/delete/', views.AssessmentComponentDeleteView.as_view(), name='component_delete'),

    # Marks Entry
    path('component/<int:component_id>/marks/', views.EnterMarksView.as_view(), name='enter_marks'),

    # CIE Calculations & Approvals
    path('course/<int:offering_id>/calculate/', views.CalculateCIEConsolidationView.as_view(), name='calculate_cie'),
    path('course/<int:offering_id>/submit/', views.SubmitCIEView.as_view(), name='submit_cie'),
    path('course/<int:offering_id>/approve/', views.ApproveCIEView.as_view(), name='approve_cie'),

    # Student View
    path('student/', views.StudentCIEView.as_view(), name='student_cie'),

    # Policies
    path('policies/', views.AssessmentPolicyListView.as_view(), name='policy_list'),
    path('policies/add/', views.AssessmentPolicyCreateView.as_view(), name='policy_add'),
    path('policies/<int:pk>/edit/', views.AssessmentPolicyUpdateView.as_view(), name='policy_edit'),
]
