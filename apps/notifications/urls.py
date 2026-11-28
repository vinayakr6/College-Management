from django.urls import path
from . import views

app_name = 'notifications'

urlpatterns = [
    # In-App Notifications Inbox
    path('', views.NotificationsHomeView.as_view(), name='inbox'),
    path('read/<int:pk>/', views.MarkNotificationReadView.as_view(), name='mark_read'),
    path('read-all/', views.MarkAllNotificationsReadView.as_view(), name='mark_all_read'),

    # Targeted Institutional Notices
    path('notices/', views.NoticeListView.as_view(), name='notice_list'),
    path('notices/add/', views.NoticeCreateView.as_view(), name='notice_add'),
    path('notices/<int:pk>/', views.NoticeDetailView.as_view(), name='notice_detail'),
    path('notices/<int:pk>/publish/', views.NoticePublishView.as_view(), name='notice_publish'),

    # Formal Service Requests & Approvals
    path('requests/', views.ServiceRequestListView.as_view(), name='request_list'),
    path('requests/add/', views.ServiceRequestCreateView.as_view(), name='request_add'),
    path('requests/export-csv/', views.ExportServiceRequestsCSVView.as_view(), name='requests_export_csv'),
    path('requests/<int:pk>/', views.ServiceRequestDetailView.as_view(), name='request_detail'),
    path('requests/<int:pk>/process/', views.ServiceRequestProcessView.as_view(), name='request_process'),
    path('requests/<int:pk>/cancel/', views.ServiceRequestCancelView.as_view(), name='request_cancel'),
]
