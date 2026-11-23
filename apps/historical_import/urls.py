from django.urls import path
from . import views

app_name = 'historical_import'

urlpatterns = [
    path('', views.ImportBatchListView.as_view(), name='batch_list'),
    path('upload/', views.ImportUploadView.as_view(), name='batch_upload'),
    path('<int:pk>/mapping/', views.ImportMappingView.as_view(), name='batch_mapping'),
    path('<int:pk>/dry-run/', views.ImportDryRunView.as_view(), name='batch_dry_run'),
    path('<int:pk>/commit/', views.ImportCommitView.as_view(), name='batch_commit'),
    path('<int:pk>/', views.ImportBatchDetailView.as_view(), name='batch_detail'),
    path('<int:pk>/export-errors/', views.ExportErrorLogView.as_view(), name='export_errors'),
    path('template/<str:import_type>/', views.DownloadSampleTemplateView.as_view(), name='download_template'),
    path('manual-entry/', views.ManualHistoricalRecordView.as_view(), name='manual_entry'),
    path('provenance/', views.ProvenanceAuditView.as_view(), name='provenance_audit'),
]
