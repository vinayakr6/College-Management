"""
Views for authentication, role-based landing dashboard, and audit trail inspection.
"""

from django.contrib.auth.views import LoginView, LogoutView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import TemplateView, ListView
from django.urls import reverse_lazy
from django.contrib import messages
from django.db.models import Q
from .models import Role, AuditEvent, UserProfile
from .permissions import RoleRequiredMixin


class UserLoginView(LoginView):
    template_name = 'registration/login.html'
    redirect_authenticated_user = True

    def get_success_url(self):
        return reverse_lazy('accounts:dashboard')

    def form_invalid(self, form):
        messages.error(self.request, "Invalid username or password. Please verify credentials.")
        return super().form_invalid(form)


class UserLogoutView(LogoutView):
    next_page = reverse_lazy('accounts:login')

    def dispatch(self, request, *args, **kwargs):
        messages.info(request, "You have been logged out securely.")
        return super().dispatch(request, *args, **kwargs)


class DashboardView(LoginRequiredMixin, TemplateView):
    """
    Main landing dashboard, dynamically tailored to the authenticated user's role.
    """
    template_name = 'accounts/dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        profile, _ = UserProfile.objects.get_or_create(user=user)

        context['profile'] = profile
        context['role'] = profile.role
        context['role_display'] = profile.get_role_display()

        # Audit and system summary for administrators and auditors
        if profile.role in [Role.SUPER_ADMIN, Role.AUDITOR] or user.is_superuser:
            context['recent_audits'] = AuditEvent.objects.all()[:8]
            context['total_users'] = UserProfile.objects.count()
            context['total_audits'] = AuditEvent.objects.count()
        else:
            context['recent_audits'] = AuditEvent.objects.filter(user=user)[:5]

        # Information on current academic framework capabilities
        context['frameworks_supported'] = [
            {'name': 'VTU Pre-2025 Schemes', 'po_count': 12, 'status': 'Coexisting Active'},
            {'name': 'VTU 2025 Scheme Onwards', 'po_count': 11, 'status': 'Coexisting Active'},
        ]
        return context


class AuditLogListView(RoleRequiredMixin, ListView):
    """
    Protected audit trail viewer accessible only to Super Administrators and Auditors.
    """
    model = AuditEvent
    template_name = 'accounts/audit_log.html'
    context_object_name = 'events'
    paginate_by = 25
    allowed_roles = (Role.SUPER_ADMIN, Role.AUDITOR)

    def get_queryset(self):
        qs = AuditEvent.objects.all().select_related('user')
        search_query = self.request.GET.get('q', '').strip()
        action_filter = self.request.GET.get('action', '').strip()

        if search_query:
            qs = qs.filter(
                Q(username_snapshot__icontains=search_query) |
                Q(user__username__icontains=search_query) |
                Q(details__icontains=search_query) |
                Q(resource_type__icontains=search_query)
            )
        if action_filter:
            qs = qs.filter(action=action_filter)

        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['search_query'] = self.request.GET.get('q', '')
        context['action_filter'] = self.request.GET.get('action', '')
        context['action_choices'] = (
            AuditEvent.objects.order_by('action')
            .values_list('action', flat=True)
            .distinct()
        )
        return context


class ProfileView(LoginRequiredMixin, TemplateView):
    """
    View user's personal profile and role metadata.
    """
    template_name = 'accounts/profile.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        profile, _ = UserProfile.objects.get_or_create(user=self.request.user)
        context['profile'] = profile
        context['user_audits'] = AuditEvent.objects.filter(user=self.request.user)[:10]
        return context
