from django.urls import path
from . import views

app_name = 'obe'

urlpatterns = [
    # Dashboard
    path('', views.OBEDashboardView.as_view(), name='dashboard'),

    # PEOs
    path('peos/', views.PEOListView.as_view(), name='peo_list'),
    path('peos/add/', views.PEOCreateView.as_view(), name='peo_add'),
    path('peos/<int:pk>/edit/', views.PEOUpdateView.as_view(), name='peo_edit'),

    # PSOs
    path('psos/', views.PSOListView.as_view(), name='pso_list'),
    path('psos/add/', views.PSOCreateView.as_view(), name='pso_add'),
    path('psos/<int:pk>/edit/', views.PSOUpdateView.as_view(), name='pso_edit'),

    # Program Outcomes (11-PO / 12-PO)
    path('pos/', views.ProgramOutcomeListView.as_view(), name='po_list'),

    # Course Outcomes (CO)
    path('course/<int:course_id>/cos/', views.CourseCOListView.as_view(), name='co_list'),
    path('course/<int:course_id>/cos/add/', views.CourseCOCreateView.as_view(), name='co_add'),
    path('co/<int:pk>/edit/', views.CourseCOUpdateView.as_view(), name='co_edit'),

    # CO-PO & CO-PSO Articulation Matrix
    path('course/<int:course_id>/matrix/', views.COPOMatrixView.as_view(), name='copo_matrix'),
    path('mapping/update/', views.UpdateCOPOMappingView.as_view(), name='mapping_update'),

    # Attainment Policies
    path('policies/', views.OBEPolicyListView.as_view(), name='policy_list'),
    path('policies/add/', views.OBEPolicyCreateView.as_view(), name='policy_add'),
    path('policies/<int:pk>/edit/', views.OBEPolicyUpdateView.as_view(), name='policy_edit'),

    # Attainment Runs
    path('attainment/', views.AttainmentRunListView.as_view(), name='attainment_list'),
    path('course-offering/<int:offering_id>/calculate-attainment/', views.CalculateCourseAttainmentView.as_view(), name='calculate_attainment'),
    path('attainment/<int:pk>/', views.CourseAttainmentDetailView.as_view(), name='attainment_detail'),
    path('attainment/<int:pk>/review/', views.ReviewAttainmentRunView.as_view(), name='review_attainment'),

    # NBA Evidence
    path('evidence/', views.NBAEvidenceListView.as_view(), name='evidence_list'),
    path('evidence/add/', views.NBAEvidenceCreateView.as_view(), name='evidence_add'),
    path('evidence/<int:pk>/edit/', views.NBAEvidenceUpdateView.as_view(), name='evidence_edit'),
    path('evidence/<int:pk>/review/', views.NBAEvidenceReviewView.as_view(), name='evidence_review'),
]
