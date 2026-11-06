"""
Unit and integration tests for accounts, permissions, authentication, and audit trails.
"""

from django.test import TestCase, Client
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
