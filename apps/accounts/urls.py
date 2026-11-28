"""
URL mappings for authentication, profile, audit trails, and user administration.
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

    # User Administration & Module Access Control
    path('users/', views.UserListView.as_view(), name='user_list'),
    path('users/new/', views.UserCreateView.as_view(), name='user_create'),
    path('users/<int:pk>/edit/', views.UserUpdateView.as_view(), name='user_update'),
    path('access-control/', views.AccessControlMatrixView.as_view(), name='access_control'),
]
