"""
Automated tests for Phase 9 Module 5: Notices, Student Requests & In-App Notifications.
Verifies audience targeting (role/department/cohort), fan-out notifications on publish,
service request state machine & mandatory rejection remarks, record-level ownership
isolation, and CSV export.
"""

from datetime import date, timedelta
from django.core.exceptions import ValidationError
from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse

from apps.accounts.models import Role
from apps.institution.models import (
    AcademicRegulationScheme, AcademicYear, Cohort, Department, Institution,
    OutcomeFrameworkType, Program
)
from apps.students.models import StudentProfile
from apps.notifications.models import (
    AudienceRole, InAppNotification, Notice, NoticeCategory, NoticePriority,
    NoticeStatus, RequestStatus, RequestType, ServiceRequest
)


class NotificationsModuleTestSuite(TestCase):
    def setUp(self):
        self.inst = Institution.objects.create(name="VTU Engineering College", code="1VA")
        self.dept_cse = Department.objects.create(institution=self.inst, name="CSE", code="CSE")
        self.dept_ece = Department.objects.create(institution=self.inst, name="ECE", code="ECE")
        self.prog_cse = Program.objects.create(department=self.dept_cse, name="B.E. CSE", code="BE-CSE")
        self.prog_ece = Program.objects.create(department=self.dept_ece, name="B.E. ECE", code="BE-ECE")
        self.ay = AcademicYear.objects.create(
            name="2024-2025", start_date="2024-08-01", end_date="2025-07-31", is_current=True
        )
        self.scheme = AcademicRegulationScheme.objects.create(
            name="VTU 2022 Scheme",
            scheme_year=2022,
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_12_PO,
            issuing_authority="VTU Belagavi",
            source_document_title="VTU 2022 Regulations",
            verification_status="VERIFIED"
        )
        self.cohort_cse = Cohort.objects.create(
            program=self.prog_cse, name="2022 CSE", expected_graduation_year=2026,
            regulation_scheme=self.scheme, admission_academic_year=self.ay
        )
        self.cohort_ece = Cohort.objects.create(
            program=self.prog_ece, name="2022 ECE", expected_graduation_year=2026,
            regulation_scheme=self.scheme, admission_academic_year=self.ay
        )

        self.hod = User.objects.create_user(username='hod_not', password='Password@123')
        self.hod.profile.role = Role.HOD
        self.hod.profile.save()

        self.faculty = User.objects.create_user(username='fac_not', password='Password@123')
        self.faculty.profile.role = Role.FACULTY
        self.faculty.profile.save()

        self.stu_cse_user = User.objects.create_user(username='stu_cse_not', password='Password@123')
        self.stu_cse_user.profile.role = Role.STUDENT
        self.stu_cse_user.profile.save()
        self.stu_cse = StudentProfile.objects.create(
            user=self.stu_cse_user, usn="1VA22CS001", program=self.prog_cse,
            cohort=self.cohort_cse, admission_date=date(2022, 9, 1)
        )

        self.stu_ece_user = User.objects.create_user(username='stu_ece_not', password='Password@123')
        self.stu_ece_user.profile.role = Role.STUDENT
        self.stu_ece_user.profile.save()
        self.stu_ece = StudentProfile.objects.create(
            user=self.stu_ece_user, usn="1VA22EC001", program=self.prog_ece,
            cohort=self.cohort_ece, admission_date=date(2022, 9, 1)
        )

    # --------------------------------------------------------
    # 1. Targeted Notice Visibility & Publish Fan-Out
    # --------------------------------------------------------
    def test_targeted_notice_visibility_and_fan_out_notifications(self):
        # Staff-only notice
        staff_notice = Notice.objects.create(
            reference_number="CIR-STAFF-01",
            title="HOD & Faculty IQAC Audit Meeting",
            category=NoticeCategory.IQAC_NBA,
            priority=NoticePriority.IMPORTANT,
            body="Mandatory attendance for faculty.",
            audience_role=AudienceRole.FACULTY_STAFF_ONLY,
            created_by=self.hod
        )
        client = Client()
        client.force_login(self.hod)
        client.post(reverse('notifications:notice_publish', kwargs={'pk': staff_notice.pk}))
        staff_notice.refresh_from_db()
        self.assertEqual(staff_notice.status, NoticeStatus.PUBLISHED)

        # Faculty receives notification; Students do NOT
        self.assertTrue(InAppNotification.objects.filter(recipient=self.faculty, title__icontains="IQAC Audit Meeting").exists())
        self.assertFalse(InAppNotification.objects.filter(recipient=self.stu_cse_user).exists())

        # CSE Student-only notice excludes ECE student
        cse_notice = Notice.objects.create(
            reference_number="CIR-CSE-STU-02",
            title="CSE Hackathon Deadline",
            category=NoticeCategory.EVENT,
            body="Only for CSE cohort.",
            audience_role=AudienceRole.STUDENTS_ONLY,
            target_department=self.dept_cse,
            created_by=self.hod
        )
        cse_notice.publish_and_notify(self.hod)

        client.force_login(self.stu_cse_user)
        self.assertEqual(client.get(reverse('notifications:notice_detail', kwargs={'pk': cse_notice.pk})).status_code, 200)
        self.assertEqual(client.get(reverse('notifications:notice_detail', kwargs={'pk': staff_notice.pk})).status_code, 403)

        # ECE student blocked from CSE-targeted notice
        client.force_login(self.stu_ece_user)
        self.assertEqual(client.get(reverse('notifications:notice_detail', kwargs={'pk': cse_notice.pk})).status_code, 403)

    # --------------------------------------------------------
    # 2. Service Request Approval, Mandatory Rejection Remarks & Isolation
    # --------------------------------------------------------
    def test_service_request_workflow_and_record_isolation(self):
        client = Client()

        # Student submits Bonafide request
        client.force_login(self.stu_cse_user)
        resp_create = client.post(reverse('notifications:request_add'), {
            'request_type': RequestType.BONAFIDE,
            'department': self.dept_cse.pk,
            'subject': 'Bonafide Certificate for Passport',
            'justification': 'Required for passport renewal verification.',
            'assigned_reviewer': self.hod.pk,
        })
        self.assertEqual(resp_create.status_code, 302)
        req = ServiceRequest.objects.get(requester=self.stu_cse_user)
        self.assertEqual(req.status, RequestStatus.SUBMITTED)
        self.assertTrue(InAppNotification.objects.filter(recipient=self.hod, title__icontains=req.request_code).exists())

        # Student cannot self-approve (403)
        resp_self_app = client.post(
            reverse('notifications:request_process', kwargs={'pk': req.pk}),
            {'status': RequestStatus.APPROVED, 'decision_remarks': 'Self approved'}
        )
        self.assertEqual(resp_self_app.status_code, 403)

        # Unrelated student CANNOT inspect CSE student's request (403)
        client.force_login(self.stu_ece_user)
        self.assertEqual(client.get(reverse('notifications:request_detail', kwargs={'pk': req.pk})).status_code, 403)

        # Reviewer cannot reject without decision remarks
        client.force_login(self.hod)
        client.post(
            reverse('notifications:request_process', kwargs={'pk': req.pk}),
            {'status': RequestStatus.REJECTED, 'decision_remarks': ''}
        )
        req.refresh_from_db()
        self.assertEqual(req.status, RequestStatus.SUBMITTED)

        # HOD approves -> creates ActionLog + notifies requester
        client.post(
            reverse('notifications:request_process', kwargs={'pk': req.pk}),
            {'status': RequestStatus.APPROVED, 'decision_remarks': 'Bonafide issued via Admin Office.'}
        )
        req.refresh_from_db()
        self.assertEqual(req.status, RequestStatus.APPROVED)
        self.assertEqual(req.action_logs.count(), 2)
        self.assertTrue(
            InAppNotification.objects.filter(recipient=self.stu_cse_user, title__icontains=req.request_code).exists()
        )

        # CSV export
        resp_csv = client.get(reverse('notifications:requests_export_csv'))
        self.assertEqual(resp_csv.status_code, 200)
        self.assertEqual(resp_csv['Content-Type'], 'text/csv')
        self.assertIn(req.request_code.encode(), resp_csv.content)

    # --------------------------------------------------------
    # 3. Notification Inbox Isolation
    # --------------------------------------------------------
    def test_notification_read_isolation(self):
        notif = InAppNotification.objects.create(
            recipient=self.stu_cse_user,
            title="Private Alert",
            message="Test"
        )
        client = Client()

        # ECE student cannot mark CSE student's notification read
        client.force_login(self.stu_ece_user)
        self.assertEqual(client.post(reverse('notifications:mark_read', kwargs={'pk': notif.pk})).status_code, 403)

        # Owner can mark read
        client.force_login(self.stu_cse_user)
        resp = client.post(reverse('notifications:mark_read', kwargs={'pk': notif.pk}))
        self.assertEqual(resp.status_code, 302)
        notif.refresh_from_db()
        self.assertTrue(notif.is_read)
