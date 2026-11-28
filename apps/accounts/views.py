"""
Views for authentication, role-based landing dashboard, audit trail inspection,
and institutional user administration.
"""

from django.contrib.auth.views import LoginView, LogoutView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect
from django.views.generic import TemplateView, ListView, CreateView, UpdateView
from django.urls import reverse_lazy
from django.contrib import messages
from django.db.models import Q
from django.contrib.auth.models import User
from .models import Role, AuditEvent, UserProfile
from .permissions import RoleRequiredMixin
from .forms import UserCreateForm, UserUpdateForm
from apps.institution.models import Department, AcademicRegulationScheme, Cohort, Program
from apps.academics.models import Course
from apps.faculty.models import FacultyProfile
from apps.students.models import StudentProfile
from apps.timetable.models import TimetableEntry, AcademicCalendarEvent
from apps.attendance.models import ClassSession, AttendanceRecord
from apps.assessment.models import CourseCIEConsolidation
from apps.examinations.models import ExaminationSession, CourseExamResult, ResultPublicationState
from apps.obe.models import CourseAttainmentRun, NBAEvidenceRecord, CourseOutcome
from apps.historical_import.models import ImportBatch
from apps.nba.models import NBACycle, SARDraftSnapshot
from apps.iqac.models import AcademicEvent, Committee
from apps.research.models import ResearchPublication, StudentProject
from apps.placements.models import ApplicationStatus, PlacementApplication, PlacementDrive
from apps.library.models import Laboratory, LibraryResource
from apps.notifications.models import Notice, NoticeStatus, RequestStatus, ServiceRequest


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

        # Institutional Counts
        context['dept_count'] = Department.objects.filter(is_active=True).count()
        context['prog_count'] = Program.objects.filter(is_active=True).count()
        context['scheme_count'] = AcademicRegulationScheme.objects.count()
        context['cohort_count'] = Cohort.objects.filter(is_active=True).count()
        context['course_count'] = Course.objects.filter(is_active=True).count()
        context['faculty_count'] = FacultyProfile.objects.filter(is_active=True).count()
        context['student_count'] = StudentProfile.objects.filter(enrollment_status='ACTIVE').count()
        context['timetable_entry_count'] = TimetableEntry.objects.filter(is_active=True).count()
        context['calendar_event_count'] = AcademicCalendarEvent.objects.count()
        context['session_count'] = ClassSession.objects.count()
        context['cie_records_count'] = CourseCIEConsolidation.objects.count()
        context['exam_session_count'] = ExaminationSession.objects.count()
        context['published_result_count'] = CourseExamResult.objects.filter(is_latest=True, status=ResultPublicationState.PUBLISHED).count()
        context['attainment_runs_count'] = CourseAttainmentRun.objects.filter(is_latest=True).count()
        context['nba_evidence_count'] = NBAEvidenceRecord.objects.count()
        context['course_outcomes_count'] = CourseOutcome.objects.count()
        context['migration_batches_count'] = ImportBatch.objects.count()
        context['nba_cycles_count'] = NBACycle.objects.count()
        context['sar_snapshots_count'] = SARDraftSnapshot.objects.count()
        context['iqac_committees_count'] = Committee.objects.filter(is_active=True).count()
        context['iqac_events_count'] = AcademicEvent.objects.count()
        context['research_pubs_count'] = ResearchPublication.objects.count()
        context['research_projects_count'] = StudentProject.objects.count()
        context['placements_drives_count'] = PlacementDrive.objects.count()
        context['placements_offers_count'] = PlacementApplication.objects.filter(
            status__in=[ApplicationStatus.OFFERED, ApplicationStatus.ACCEPTED]
        ).count()
        context['library_titles_count'] = LibraryResource.objects.filter(is_active=True).count()
        context['labs_count'] = Laboratory.objects.filter(is_active=True).count()
        context['published_notices_count'] = Notice.objects.filter(status=NoticeStatus.PUBLISHED).count()
        context['pending_requests_count'] = ServiceRequest.objects.filter(
            status__in=[RequestStatus.SUBMITTED, RequestStatus.UNDER_REVIEW, RequestStatus.HOD_ENDORSED]
        ).count()
        context['total_users'] = UserProfile.objects.count()

        # Audit and system summary for administrators and auditors
        if profile.role in [Role.SUPER_ADMIN, Role.AUDITOR] or user.is_superuser:
            context['recent_audits'] = AuditEvent.objects.all()[:8]
            context['total_audits'] = AuditEvent.objects.count()
        else:
            context['recent_audits'] = AuditEvent.objects.filter(user=user)[:5]

        # Information on current academic framework capabilities
        context['frameworks_supported'] = [
            {'name': 'VTU Pre-2025 Schemes', 'po_count': 12, 'status': 'Coexisting Active'},
            {'name': 'VTU 2025 Scheme Onwards', 'po_count': 11, 'status': 'Coexisting Active'},
        ]

        # Recent schemes
        context['recent_schemes'] = AcademicRegulationScheme.objects.all()[:4]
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


# =========================================================================
# User Administration Views (Super Administrator & Principal only)
# =========================================================================

class UserListView(RoleRequiredMixin, ListView):
    """
    Institutional user roster, filterable by role, department, and USN/EMP ID.
    """
    model = User
    template_name = 'accounts/user_list.html'
    context_object_name = 'users_list'
    paginate_by = 20
    allowed_roles = (Role.SUPER_ADMIN, Role.PRINCIPAL)

    def get_queryset(self):
        qs = User.objects.select_related('profile', 'profile__department').order_by('username')
        role_filter = self.request.GET.get('role', '').strip()
        dept_filter = self.request.GET.get('dept', '').strip()
        search_q = self.request.GET.get('q', '').strip()

        if role_filter:
            qs = qs.filter(profile__role=role_filter)
        if dept_filter:
            qs = qs.filter(profile__department_id=dept_filter)
        if search_q:
            qs = qs.filter(
                Q(username__icontains=search_q) |
                Q(first_name__icontains=search_q) |
                Q(last_name__icontains=search_q) |
                Q(email__icontains=search_q) |
                Q(profile__employee_or_usn__icontains=search_q)
            )
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['roles'] = Role.choices
        context['departments'] = Department.objects.filter(is_active=True)
        context['selected_role'] = self.request.GET.get('role', '')
        context['selected_dept'] = self.request.GET.get('dept', '')
        context['search_q'] = self.request.GET.get('q', '')
        return context


class UserCreateView(RoleRequiredMixin, CreateView):
    """
    Administrative account creation with institutional role and department assignment.
    """
    model = User
    form_class = UserCreateForm
    template_name = 'accounts/user_form.html'
    success_url = reverse_lazy('accounts:user_list')
    allowed_roles = (Role.SUPER_ADMIN, Role.PRINCIPAL)

    def form_valid(self, form):
        response = super().form_valid(form)
        user = self.object
        AuditEvent.log(
            action='USER_CREATED',
            user=self.request.user,
            request=self.request,
            resource_type='auth.User',
            resource_id=str(user.pk),
            details=f"Created user '{user.username}' with role '{user.profile.get_role_display()}' in department '{user.profile.department_name}'."
        )
        messages.success(self.request, f"User account '{user.username}' created successfully.")
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['is_create'] = True
        return context


class UserUpdateView(RoleRequiredMixin, UpdateView):
    """
    Administrative edit view for user roles, department affiliations, and active status.
    """
    model = User
    form_class = UserUpdateForm
    template_name = 'accounts/user_form.html'
    success_url = reverse_lazy('accounts:user_list')
    allowed_roles = (Role.SUPER_ADMIN, Role.PRINCIPAL)

    def form_valid(self, form):
        old_role = self.object.profile.role
        response = super().form_valid(form)
        new_role = self.object.profile.role

        details = f"Updated user '{self.object.username}'."
        action = 'USER_UPDATED'
        if old_role != new_role:
            action = 'ROLE_CHANGED'
            details += f" Role changed from '{old_role}' to '{new_role}'."

        AuditEvent.log(
            action=action,
            user=self.request.user,
            request=self.request,
            resource_type='auth.User',
            resource_id=str(self.object.pk),
            details=details
        )
        messages.success(self.request, f"User account '{self.object.username}' updated successfully.")
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['is_create'] = False
        context['target_user'] = self.object
        return context


class AccessControlMatrixView(RoleRequiredMixin, TemplateView):
    """
    Super Administrator interface to configure per-role module access policies.
    Directly controls both left-sidebar visibility and server-side route permissions.
    """
    template_name = 'accounts/access_control.html'
    allowed_roles = (Role.SUPER_ADMIN,)

    def _configurable_roles(self):
        return [(code, label) for code, label in Role.choices if code != Role.SUPER_ADMIN]

    def get_context_data(self, **kwargs):
        from apps.accounts.module_access import ERP_MODULES, get_role_effective_modules
        ctx = super().get_context_data(**kwargs)
        roles = self._configurable_roles()
        role_effective = {code: get_role_effective_modules(code) for code, _ in roles}

        matrix_rows = []
        for mod in ERP_MODULES:
            row_cells = []
            for r_code, r_label in roles:
                row_cells.append({
                    'role_code': r_code,
                    'role_label': r_label,
                    'enabled': mod['key'] in role_effective[r_code],
                })
            matrix_rows.append({
                'key': mod['key'],
                'label': mod['label'],
                'section': mod['section'],
                'icon': mod['icon'],
                'cells': row_cells,
            })

        ctx['roles'] = roles
        ctx['matrix_rows'] = matrix_rows
        return ctx

    def post(self, request, *args, **kwargs):
        from apps.accounts.models import RoleModuleAccess
        from apps.accounts.module_access import ALL_MODULE_KEYS, DEFAULT_ROLE_MODULES

        if request.POST.get('action') == 'reset_defaults':
            RoleModuleAccess.objects.all().delete()
            AuditEvent.log(
                action='ACCESS_CONTROL_RESET',
                user=request.user,
                request=request,
                resource_type='RoleModuleAccess',
                details="Super Admin reset role module permissions to system defaults."
            )
            messages.info(request, "Role module permissions restored to system defaults.")
            return redirect('accounts:access_control')

        roles = self._configurable_roles()
        changes = 0
        for r_code, _ in roles:
            for mod_key in ALL_MODULE_KEYS:
                field_name = f"perm_{r_code}__{mod_key}"
                desired = field_name in request.POST
                default_val = mod_key in DEFAULT_ROLE_MODULES.get(r_code, set())

                if desired == default_val:
                    # Remove override if matches system default
                    deleted, _ = RoleModuleAccess.objects.filter(role=r_code, module_key=mod_key).delete()
                    changes += deleted
                else:
                    obj, created = RoleModuleAccess.objects.update_or_create(
                        role=r_code,
                        module_key=mod_key,
                        defaults={'is_enabled': desired, 'updated_by': request.user}
                    )
                    changes += 1

        AuditEvent.log(
            action='ACCESS_CONTROL_UPDATED',
            user=request.user,
            request=request,
            resource_type='RoleModuleAccess',
            details=f"Admin updated Role x Module access matrix ({changes} override updates)."
        )
        messages.success(request, "Role-based module permissions saved. Visible navigation and access control updated immediately.")
        return redirect('accounts:access_control')
