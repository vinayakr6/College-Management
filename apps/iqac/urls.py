from django.urls import path
from . import views

app_name = 'iqac'

urlpatterns = [
    # IQAC Dashboard
    path('', views.IQACDashboardView.as_view(), name='dashboard'),

    # Committees & Membership
    path('committees/', views.CommitteeListView.as_view(), name='committee_list'),
    path('committees/add/', views.CommitteeCreateView.as_view(), name='committee_add'),
    path('committees/<int:pk>/', views.CommitteeDetailView.as_view(), name='committee_detail'),
    path('committees/<int:pk>/edit/', views.CommitteeUpdateView.as_view(), name='committee_edit'),
    path('committees/<int:committee_id>/members/add/', views.CommitteeMemberAddView.as_view(), name='member_add'),
    path('members/<int:pk>/toggle/', views.CommitteeMemberToggleView.as_view(), name='member_toggle'),

    # Meetings, Agendas, Minutes & Action Items
    path('meetings/', views.MeetingListView.as_view(), name='meeting_list'),
    path('meetings/add/', views.MeetingCreateView.as_view(), name='meeting_add'),
    path('meetings/<int:pk>/', views.MeetingDetailView.as_view(), name='meeting_detail'),
    path('meetings/<int:pk>/edit/', views.MeetingUpdateView.as_view(), name='meeting_edit'),
    path('meetings/<int:pk>/approve/', views.MeetingApproveView.as_view(), name='meeting_approve'),
    path('meetings/<int:meeting_id>/actions/add/', views.ActionItemCreateView.as_view(), name='action_add'),
    path('actions/<int:pk>/update/', views.ActionItemUpdateView.as_view(), name='action_update'),

    # Academic Events, Workshops, Seminars & FDPs
    path('events/', views.AcademicEventListView.as_view(), name='event_list'),
    path('events/add/', views.AcademicEventCreateView.as_view(), name='event_add'),
    path('events/<int:pk>/', views.AcademicEventDetailView.as_view(), name='event_detail'),
    path('events/<int:pk>/edit/', views.AcademicEventUpdateView.as_view(), name='event_edit'),
    path('events/<int:pk>/approve/', views.AcademicEventApproveView.as_view(), name='event_approve'),
    path('events/<int:event_id>/participants/add/', views.EventParticipationAddView.as_view(), name='participant_add'),
    path('events/<int:pk>/export-csv/', views.EventParticipationExportCSVView.as_view(), name='event_export_csv'),

    # Quality Initiatives & NBA Evidence Linkage
    path('initiatives/', views.QualityInitiativeListView.as_view(), name='initiative_list'),
    path('initiatives/add/', views.QualityInitiativeCreateView.as_view(), name='initiative_add'),
    path('initiatives/<int:pk>/edit/', views.QualityInitiativeUpdateView.as_view(), name='initiative_edit'),
    path('evidence/link/<str:source_type>/<int:pk>/', views.CreateNBAEvidenceFromIQACView.as_view(), name='link_nba_evidence'),

    # Versioned IQAC Annual Reports
    path('reports/', views.IQACAnnualReportListView.as_view(), name='report_list'),
    path('reports/generate/', views.IQACAnnualReportGenerateView.as_view(), name='report_generate'),
    path('reports/<int:pk>/', views.IQACAnnualReportDetailView.as_view(), name='report_detail'),
    path('reports/<int:pk>/approve/', views.IQACAnnualReportApproveView.as_view(), name='report_approve'),
    path('reports/<int:pk>/export-csv/', views.IQACAnnualReportExportCSVView.as_view(), name='report_export_csv'),
]
