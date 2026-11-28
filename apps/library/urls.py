from django.urls import path
from . import views

app_name = 'library'

urlpatterns = [
    path('', views.LibraryLabDashboardView.as_view(), name='dashboard'),

    # Library Catalogue & Circulation
    path('catalogue/', views.LibraryCatalogueListView.as_view(), name='catalogue_list'),
    path('catalogue/add/', views.LibraryResourceCreateView.as_view(), name='resource_add'),
    path('catalogue/export-csv/', views.CatalogueExportCSVView.as_view(), name='catalogue_export_csv'),
    path('my-loans/', views.MyLibraryLoansView.as_view(), name='my_loans'),
    path('circulation/', views.CirculationDeskView.as_view(), name='circulation_desk'),
    path('circulation/issue/', views.IssueBookView.as_view(), name='issue_book'),
    path('circulation/<int:pk>/return/', views.ReturnBookView.as_view(), name='return_book'),

    # Laboratories, Assets & Maintenance
    path('labs/', views.LaboratoryListView.as_view(), name='lab_list'),
    path('labs/add/', views.LaboratoryCreateView.as_view(), name='lab_add'),
    path('labs/<int:pk>/', views.LaboratoryDetailView.as_view(), name='lab_detail'),
    path('labs/<int:lab_id>/utilization/add/', views.LabUtilizationCreateView.as_view(), name='lab_utilization_add'),
    path('labs/<int:pk>/link-nba/', views.CreateNBAEvidenceFromLabView.as_view(), name='lab_link_nba'),

    path('assets/', views.AssetListView.as_view(), name='asset_list'),
    path('assets/add/', views.AssetCreateView.as_view(), name='asset_add'),
    path('assets/export-csv/', views.AssetExportCSVView.as_view(), name='asset_export_csv'),

    path('maintenance/', views.MaintenanceListView.as_view(), name='maintenance_list'),
    path('maintenance/add/', views.MaintenanceCreateView.as_view(), name='maintenance_add'),
]
