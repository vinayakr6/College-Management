"""
Unit and integration tests for accounts, permissions, authentication, and audit trails.
"""

from django.test import TestCase, Client, override_settings
from django.urls import reverse
from django.contrib.auth.models import User, Group
from .models import Role, UserProfile, AuditEvent


class AccountsSecurityAndAuthTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.password = 'SafeTestPassword#2026'

        # Create test users with various roles
        self.admin_user = User.objects.create_user(
            username='admin_test',
            password=self.password,
            is_staff=True,
            is_superuser=True
        )
        self.admin_user.profile.role = Role.SUPER_ADMIN
        self.admin_user.profile.save()

        self.faculty_user = User.objects.create_user(
            username='faculty_test',
            password=self.password
        )
        self.faculty_user.profile.role = Role.FACULTY
        self.faculty_user.profile.save()

        self.student_user = User.objects.create_user(
            username='student_test',
            password=self.password
        )
        self.student_user.profile.role = Role.STUDENT
        self.student_user.profile.save()

        self.auditor_user = User.objects.create_user(
            username='auditor_test',
            password=self.password
        )
        self.auditor_user.profile.role = Role.AUDITOR
        self.auditor_user.profile.save()

    def test_anonymous_user_redirected_from_protected_dashboard(self):
        """Anonymous requests to protected home page must redirect to login."""
        response = self.client.get(reverse('accounts:dashboard'))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('accounts:login'), response.url)

    def test_anonymous_user_redirected_from_audit_log(self):
        """Anonymous requests to audit log must redirect to login."""
        response = self.client.get(reverse('accounts:audit_log'))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('accounts:login'), response.url)

    def test_successful_login_and_audit_event_logged(self):
        """Logging in with valid credentials must succeed and record LOGIN_SUCCESS in audit."""
        response = self.client.post(reverse('accounts:login'), {
            'username': 'faculty_test',
            'password': self.password
        }, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['user'].is_authenticated)

        # Verify audit log
        audit = AuditEvent.objects.filter(action='LOGIN_SUCCESS', user=self.faculty_user).first()
        self.assertIsNotNone(audit)
        self.assertIn("logged in successfully", audit.details)

    def test_failed_login_logs_audit_event(self):
        """Failed login attempts must record LOGIN_FAILED in audit log."""
        response = self.client.post(reverse('accounts:login'), {
            'username': 'faculty_test',
            'password': 'WrongPassword123'
        })
        self.assertEqual(response.status_code, 200)  # form invalid re-renders
        audit = AuditEvent.objects.filter(action='LOGIN_FAILED').first()
        self.assertIsNotNone(audit)
        self.assertIn("faculty_test", audit.details)

    def test_logout_clears_session_and_records_audit(self):
        """Logging out must terminate session, redirect, and record LOGOUT audit."""
        self.client.login(username='faculty_test', password=self.password)
        response = self.client.post(reverse('accounts:logout'), follow=True)
        self.assertEqual(response.status_code, 200)

        # Session should now be anonymous
        self.assertFalse(response.context['user'].is_authenticated)
        audit = AuditEvent.objects.filter(action='LOGOUT', user=self.faculty_user).first()
        self.assertIsNotNone(audit)

    def test_server_side_permission_blocks_unauthorized_roles(self):
        """
        Student must be denied access (HTTP 403) when attempting to view audit log.
        Must write PERMISSION_DENIED to AuditEvent.
        """
        self.client.login(username='student_test', password=self.password)
        response = self.client.get(reverse('accounts:audit_log'))
        self.assertEqual(response.status_code, 403)

        denial_audit = AuditEvent.objects.filter(
            action='PERMISSION_DENIED',
            user=self.student_user
        ).first()
        self.assertIsNotNone(denial_audit)
        self.assertIn("/audit-log/", denial_audit.details)

    def test_superadmin_can_access_audit_log(self):
        """Super Admin can access audit log page."""
        self.client.login(username='admin_test', password=self.password)
        response = self.client.get(reverse('accounts:audit_log'))
        self.assertEqual(response.status_code, 200)

    def test_auditor_can_access_audit_log(self):
        """Auditor role has authorized read-only access to audit log."""
        self.client.login(username='auditor_test', password=self.password)
        response = self.client.get(reverse('accounts:audit_log'))
        self.assertEqual(response.status_code, 200)

    def test_dashboard_displays_11po_and_12po_coexistence(self):
        """Dashboard must communicate support for both 11-PO and 12-PO schemes."""
        self.client.login(username='admin_test', password=self.password)
        response = self.client.get(reverse('accounts:dashboard'))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode('utf-8')
        self.assertIn('VTU Pre-2025 Schemes', content)
        self.assertIn('VTU 2025 Scheme Onwards', content)
        self.assertIn('11', content)
        self.assertIn('12', content)

    def test_user_group_synchronization(self):
        """User profile creation must place user into the correct Django Group."""
        user = User.objects.create_user(username='new_hod', password=self.password)
        user.profile.role = Role.HOD
        user.profile.save()
        user.refresh_from_db()

        group_names = [g.name for g in user.groups.all()]
        self.assertIn(Role.HOD.label, group_names)

    def test_user_administration_access_control(self):
        """Super Admin can access user roster; Student is denied (HTTP 403)."""
        # Admin access
        self.client.login(username='admin_test', password=self.password)
        response = self.client.get(reverse('accounts:user_list'))
        self.assertEqual(response.status_code, 200)

        # Student blocked
        self.client.login(username='student_test', password=self.password)
        response = self.client.get(reverse('accounts:user_list'))
        self.assertEqual(response.status_code, 403)

    def test_admin_create_user_and_audit_event(self):
        """Admin creating a user creates profile and logs USER_CREATED."""
        self.client.login(username='admin_test', password=self.password)
        response = self.client.post(reverse('accounts:user_create'), {
            'username': 'new_faculty_emp',
            'password': 'NewUserPass#2026',
            'first_name': 'Dr. Rajesh',
            'last_name': 'Varma',
            'email': 'rajesh@college.edu',
            'role': Role.FACULTY,
            'employee_or_usn': 'EMP-CSE-99'
        }, follow=True)
        self.assertEqual(response.status_code, 200)

        new_user = User.objects.filter(username='new_faculty_emp').first()
        self.assertIsNotNone(new_user)
        self.assertEqual(new_user.profile.role, Role.FACULTY)
        self.assertEqual(new_user.profile.employee_or_usn, 'EMP-CSE-99')

        audit = AuditEvent.objects.filter(action='USER_CREATED', resource_id=str(new_user.pk)).first()
        self.assertIsNotNone(audit)
        self.assertIn("new_faculty_emp", audit.details)

    def test_admin_update_user_role_and_audit_event(self):
        """Updating user role logs ROLE_CHANGED audit event."""
        self.client.login(username='admin_test', password=self.password)
        target = self.faculty_user
        response = self.client.post(reverse('accounts:user_update', kwargs={'pk': target.pk}), {
            'email': target.email,
            'first_name': target.first_name,
            'last_name': target.last_name,
            'role': Role.HOD,
            'employee_or_usn': 'EMP-CSE-HOD',
            'is_active_in_college': True
        }, follow=True)
        self.assertEqual(response.status_code, 200)

        target.profile.refresh_from_db()
        self.assertEqual(target.profile.role, Role.HOD)

        audit = AuditEvent.objects.filter(action='ROLE_CHANGED', resource_id=str(target.pk)).first()
        self.assertIsNotNone(audit)
        self.assertIn("Role changed from 'FACULTY' to 'HOD'", audit.details)

    def test_left_sidebar_visibility_and_admin_module_access_control(self):
        """
        Verifies collapsible left-sidebar renders only permitted modules,
        and Admin role/user module access controls enforce both visibility and HTTP 403.
        """
        from apps.accounts.models import RoleModuleAccess
        from apps.accounts.module_access import DEFAULT_ROLE_MODULES

        # 1. Student default sidebar shows Library & My Attendance, hides Audit Trail & Historical Import
        self.client.login(username='student_test', password=self.password)
        dash_stu = self.client.get(reverse('accounts:dashboard'))
        self.assertEqual(dash_stu.status_code, 200)
        self.assertContains(dash_stu, 'id="erpSidebar"')
        self.assertContains(dash_stu, 'sidebarToggleBtn')
        self.assertContains(dash_stu, 'My Attendance')
        self.assertContains(dash_stu, reverse('library:catalogue_list'))
        self.assertNotContains(dash_stu, reverse('accounts:audit_log'))
        self.assertNotContains(dash_stu, reverse('historical_import:batch_list'))
        self.assertNotContains(dash_stu, reverse('accounts:access_control'))

        # Student cannot open Admin Access Control matrix
        self.assertEqual(self.client.get(reverse('accounts:access_control')).status_code, 403)

        # 2. Admin revokes 'library' for Role.STUDENT via Access Control Matrix
        self.client.login(username='admin_test', password=self.password)
        post_data = {}
        for role_code, mods in DEFAULT_ROLE_MODULES.items():
            if role_code == Role.SUPER_ADMIN:
                continue
            for m_key in mods:
                if role_code == Role.STUDENT and m_key == 'library':
                    continue  # revoke library from Student
                post_data[f'perm_{role_code}__{m_key}'] = 'on'

        resp_matrix = self.client.post(reverse('accounts:access_control'), post_data, follow=True)
        self.assertEqual(resp_matrix.status_code, 200)
        rule = RoleModuleAccess.objects.get(role=Role.STUDENT, module_key='library')
        self.assertFalse(rule.is_enabled)

        # Student no longer sees Library in sidebar AND direct GET to /library/catalogue/ returns 403
        self.client.login(username='student_test', password=self.password)
        dash_after_revoke = self.client.get(reverse('accounts:dashboard'))
        self.assertNotContains(dash_after_revoke, reverse('library:catalogue_list'))
        self.assertEqual(self.client.get(reverse('library:catalogue_list')).status_code, 403)

        # 3. Admin grants 'academics' explicitly to this student & revokes 'placements' per user
        self.client.login(username='admin_test', password=self.password)
        self.client.post(reverse('accounts:user_update', kwargs={'pk': self.student_user.pk}), {
            'email': self.student_user.email,
            'first_name': self.student_user.first_name,
            'last_name': self.student_user.last_name,
            'role': Role.STUDENT,
            'employee_or_usn': '',
            'is_active_in_college': True,
            'granted_modules': ['academics'],
            'revoked_modules': ['placements'],
        })

        self.client.login(username='student_test', password=self.password)
        dash_override = self.client.get(reverse('accounts:dashboard'))
        self.assertContains(dash_override, reverse('academics:course_list'))
        self.assertNotContains(dash_override, reverse('placements:drive_list'))
        self.assertEqual(self.client.get(reverse('academics:course_list')).status_code, 200)
        self.assertEqual(self.client.get(reverse('placements:drive_list')).status_code, 403)

    def test_role_tailored_dashboards_render_widgets(self):
        """Verifies all 5 reference role dashboards render pastel KPIs and analytical panels."""
        principal = User.objects.create_user(username='principal_test', password=self.password)
        principal.profile.role = Role.PRINCIPAL
        principal.profile.save()

        hod = User.objects.create_user(username='hod_test', password=self.password)
        hod.profile.role = Role.HOD
        hod.profile.save()

        checks = [
            ('admin_test', 'Administrator Dashboard', 'User Distribution', 'Recent Activities'),
            ('principal_test', 'Principal Dashboard', 'Key Performance', 'Pending Approvals'),
            ('hod_test', 'HOD Dashboard', 'PO / CO Attainment', 'Department Actions'),
            ('faculty_test', 'Faculty Dashboard', 'My Classes', 'Quick Actions'),
            ('student_test', 'Student Dashboard', 'My Courses', 'Quick Links'),
        ]
        for uname, title, left_panel, right_panel in checks:
            self.client.login(username=uname, password=self.password)
            resp = self.client.get(reverse('accounts:dashboard'))
            self.assertEqual(resp.status_code, 200)
            self.assertContains(resp, title)
            self.assertContains(resp, left_panel)
            self.assertContains(resp, right_panel)
            self.assertContains(resp, 'kpi-pastel-card')

    def test_all_eight_role_dashboards_render(self):
        """Verifies EXAM_CELL, IQAC_NBA, and AUDITOR dashboards also render cleanly."""
        exam_user = User.objects.create_user(username='exam_test', password=self.password)
        exam_user.profile.role = Role.EXAM_CELL
        exam_user.profile.save()

        iqac_user = User.objects.create_user(username='iqac_test', password=self.password)
        iqac_user.profile.role = Role.IQAC_NBA
        iqac_user.profile.save()

        checks = [
            ('exam_test', 'Examination Cell Dashboard', 'Examination Schedule', 'Marks Processing'),
            ('iqac_test', 'IQAC &amp; NBA Coordinator Dashboard', 'NBA Evidence Readiness', 'Pending Documentation'),
            ('auditor_test', f'{Role.AUDITOR.label} Dashboard', 'Active Regulation Schemes', 'Read-Only Verification Links'),
        ]
        for uname, title, left_panel, right_panel in checks:
            self.client.login(username=uname, password=self.password)
            resp = self.client.get(reverse('accounts:dashboard'))
            self.assertEqual(resp.status_code, 200)
            self.assertContains(resp, title)
            self.assertContains(resp, left_panel)
            self.assertContains(resp, right_panel)
            self.assertContains(resp, 'kpi-pastel-card')

    def test_login_page_gates_dev_quick_login_strictly(self):
        """Dev quick-login buttons & passwords must never render when DEBUG=False or opt-in is False."""
        with override_settings(DEBUG=False, ENABLE_DEV_QUICK_LOGIN=True):
            resp = self.client.get(reverse('accounts:login'))
            self.assertEqual(resp.status_code, 200)
            self.assertNotContains(resp, 'data-demo-user')
            self.assertNotContains(resp, 'Quick Login')
            self.assertNotContains(resp, 'CollegeAdmin@2026')

        with override_settings(DEBUG=True, ENABLE_DEV_QUICK_LOGIN=False):
            resp = self.client.get(reverse('accounts:login'))
            self.assertEqual(resp.status_code, 200)
            self.assertNotContains(resp, 'data-demo-user')
            self.assertNotContains(resp, 'Quick Login')
            self.assertNotContains(resp, 'CollegeAdmin@2026')

        with override_settings(DEBUG=True, ENABLE_DEV_QUICK_LOGIN=True):
            resp = self.client.get(reverse('accounts:login'))
            self.assertEqual(resp.status_code, 200)
            self.assertContains(resp, 'data-demo-user')
            self.assertContains(resp, 'Quick Login (Development Only)')
