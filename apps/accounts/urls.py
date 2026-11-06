"""
URL mappings for authentication, profile, and audit trails.
"""

from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    path('', views.DashboardView.as_view(), name='dashboard'),
    path('login/', views.UserLoginView.as_view(), name='login'),
    path('logout/', views.UserLogoutView.as_view(), name='logout'),
    path('profile/', views.ProfileView.as_view(), name='profile'),
    path('audit-log/', views.AuditLogListView.as_view(), name='audit_log'),
]
