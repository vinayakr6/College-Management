from django.urls import path
from . import views

app_name = 'nba'

urlpatterns = [
    # Dashboards
    path('', views.NBADashboardView.as_view(), name='dashboard'),
    path('attainment/', views.TraceableAttainmentDashboardView.as_view(), name='attainment_dashboard'),
    path('audit/missing-data/', views.MissingDataAuditView.as_view(), name='missing_data_audit'),

    # Accreditation Cycles
    path('cycles/', views.NBACycleListView.as_view(), name='cycle_list'),
    path('cycles/add/', views.NBACycleCreateView.as_view(), name='cycle_add'),
    path('cycles/<int:pk>/', views.NBACycleDetailView.as_view(), name='cycle_detail'),
    path('cycles/<int:pk>/edit/', views.NBACycleUpdateView.as_view(), name='cycle_edit'),

    # Evidence Readiness Matrix
    path('cycles/<int:cycle_id>/readiness/', views.EvidenceReadinessMatrixView.as_view(), name='readiness_matrix'),
    path('readiness/<int:pk>/update/', views.UpdateReadinessItemStatusView.as_view(), name='readiness_update'),

    # SAR Criterion 3 Generation & Snapshots
    path('cycles/<int:cycle_id>/generate-sar-c3/', views.SARCriterion3GenerateView.as_view(), name='generate_sar_c3'),
    path('sar/<int:pk>/', views.SARDraftDetailView.as_view(), name='sar_detail'),
    path('sar/<int:pk>/review/', views.SARPeerReviewView.as_view(), name='sar_review'),
    path('sar/<int:pk>/export/<str:table_name>/', views.SARDraftExportCSVView.as_view(), name='sar_export_csv'),
]
