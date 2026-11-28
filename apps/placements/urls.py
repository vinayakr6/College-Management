from django.urls import path
from . import views

app_name = 'placements'

urlpatterns = [
    path('', views.PlacementDashboardView.as_view(), name='dashboard'),

    # Recruiting Partners
    path('partners/', views.PartnerListView.as_view(), name='partner_list'),
    path('partners/add/', views.PartnerCreateView.as_view(), name='partner_add'),

    # Placement & Internship Drives
    path('drives/', views.PlacementDriveListView.as_view(), name='drive_list'),
    path('drives/add/', views.PlacementDriveCreateView.as_view(), name='drive_add'),
    path('drives/<int:pk>/', views.PlacementDriveDetailView.as_view(), name='drive_detail'),
    path('drives/<int:pk>/apply/', views.ApplyDriveView.as_view(), name='drive_apply'),
    path('applications/<int:pk>/update/', views.ApplicationUpdateOfferView.as_view(), name='application_update'),
    path('offers/export-csv/', views.OfferExportCSVView.as_view(), name='offers_export_csv'),

    # Student Internships
    path('internships/', views.InternshipListView.as_view(), name='internship_list'),
    path('internships/add/', views.InternshipCreateView.as_view(), name='internship_add'),
    path('internships/<int:pk>/', views.InternshipDetailView.as_view(), name='internship_detail'),
    path('internships/<int:pk>/evaluate/', views.InternshipEvaluateView.as_view(), name='internship_evaluate'),
    path('internships/export-csv/', views.InternshipExportCSVView.as_view(), name='internships_export_csv'),

    # Pre-Placement Training
    path('trainings/', views.TrainingListView.as_view(), name='training_list'),
    path('trainings/add/', views.TrainingCreateView.as_view(), name='training_add'),

    # NBA Criterion 4 Evidence Linkage
    path('evidence/link/<str:source_type>/<int:pk>/', views.CreateNBAEvidenceFromPlacementView.as_view(), name='link_nba_evidence'),
]
