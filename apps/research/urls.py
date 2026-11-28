from django.urls import path
from . import views

app_name = 'research'

urlpatterns = [
    path('', views.ResearchDashboardView.as_view(), name='dashboard'),

    # Publications
    path('publications/', views.PublicationListView.as_view(), name='publication_list'),
    path('publications/add/', views.PublicationCreateView.as_view(), name='publication_add'),
    path('publications/<int:pk>/edit/', views.PublicationUpdateView.as_view(), name='publication_edit'),
    path('publications/<int:pk>/verify/', views.PublicationVerifyView.as_view(), name='publication_verify'),
    path('publications/export-csv/', views.PublicationExportCSVView.as_view(), name='publication_export_csv'),

    # Grants & Consultancy
    path('grants/', views.GrantListView.as_view(), name='grant_list'),
    path('grants/add/', views.GrantCreateView.as_view(), name='grant_add'),
    path('grants/<int:pk>/edit/', views.GrantUpdateView.as_view(), name='grant_edit'),
    path('grants/export-csv/', views.GrantExportCSVView.as_view(), name='grant_export_csv'),

    # Patents & IP
    path('patents/', views.PatentListView.as_view(), name='patent_list'),
    path('patents/add/', views.PatentCreateView.as_view(), name='patent_add'),
    path('patents/<int:pk>/edit/', views.PatentUpdateView.as_view(), name='patent_edit'),

    # Student Projects (Scheme-Aware 11-PO / 12-PO)
    path('projects/', views.StudentProjectListView.as_view(), name='project_list'),
    path('projects/add/', views.StudentProjectCreateView.as_view(), name='project_add'),
    path('projects/<int:pk>/', views.StudentProjectDetailView.as_view(), name='project_detail'),
    path('projects/<int:pk>/edit/', views.StudentProjectUpdateView.as_view(), name='project_edit'),
    path('projects/<int:project_id>/members/add/', views.StudentProjectMemberAddView.as_view(), name='project_member_add'),
    path('projects/<int:pk>/evaluate/', views.StudentProjectEvaluateView.as_view(), name='project_evaluate'),
    path('projects/export-csv/', views.StudentProjectExportCSVView.as_view(), name='project_export_csv'),

    # NBA Evidence Linkage
    path('evidence/link/<str:source_type>/<int:pk>/', views.CreateNBAEvidenceFromResearchView.as_view(), name='link_nba_evidence'),
]
