"""
Management command to seed synthetic Targeted Notices, Service Requests,
Workflow Action Logs, and In-App Notifications.
"""

from datetime import timedelta
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.urls import reverse
from django.utils import timezone

from apps.institution.models import Department
from apps.students.models import StudentProfile
from apps.notifications.models import (
    AudienceRole, InAppNotification, Notice, NoticeCategory,
    NoticePriority, NoticeStatus, NotificationType, RequestActionLog,
    RequestStatus, RequestType, ServiceRequest
)


class Command(BaseCommand):
    help = "Seeds synthetic Phase 9 Targeted Notices, Service Requests & In-App Notifications"

    def handle(self, *args, **options):
        self.stdout.write("Starting Phase 9 Module 5 (Notices, Requests & Notifications) seeding...")

        principal, _ = User.objects.get_or_create(username='principal')
        hod_cse, _ = User.objects.get_or_create(username='hod_cse')
        iqac_coord, _ = User.objects.get_or_create(username='iqac_coord')
        student_demo, _ = User.objects.get_or_create(username='student_demo')
        dept_cse = Department.objects.filter(code='CSE').first() or Department.objects.first()

        today = timezone.localdate()

        # 1. Targeted Notices
        n1, created1 = Notice.objects.get_or_create(
            reference_number='CIR-2024-IQAC-01',
            defaults={
                'title': 'NBA Accreditation Mock Audit & Course File Verification Schedule',
                'category': NoticeCategory.IQAC_NBA,
                'priority': NoticePriority.IMPORTANT,
                'body': 'All faculty teaching VTU 2022 (12-PO) and 2025 (11-PO) schemes must verify their CO-PO matrices and CIE/SEE attainment logs prior to the mock IQAC review.',
                'audience_role': AudienceRole.FACULTY_STAFF_ONLY,
                'target_department': dept_cse,
                'status': NoticeStatus.DRAFT,
                'valid_until': today + timedelta(days=30),
                'is_pinned': True,
                'created_by': iqac_coord,
            }
        )
        if created1 or n1.status == NoticeStatus.DRAFT:
            n1.publish_and_notify(principal, target_url=reverse('notifications:notice_detail', kwargs={'pk': n1.pk}))

        n2, created2 = Notice.objects.get_or_create(
            reference_number='CIR-2024-PLC-02',
            defaults={
                'title': 'Pre-Placement Aptitude & Coding Assessment Mandatory Registration',
                'category': NoticeCategory.PLACEMENT,
                'priority': NoticePriority.URGENT,
                'body': 'Final and pre-final year students are instructed to review open placement drives and confirm their cumulative CGPA details before the Friday deadline.',
                'audience_role': AudienceRole.STUDENTS_ONLY,
                'target_department': dept_cse,
                'status': NoticeStatus.DRAFT,
                'valid_until': today + timedelta(days=14),
                'created_by': hod_cse,
            }
        )
        if created2 or n2.status == NoticeStatus.DRAFT:
            n2.publish_and_notify(hod_cse, target_url=reverse('notifications:notice_detail', kwargs={'pk': n2.pk}))

        # 2. Student Service Requests & Approval History
        stu_prof = StudentProfile.objects.filter(user=student_demo).first()
        req1, req_created = ServiceRequest.objects.get_or_create(
            request_code='REQ-2024-NOC-001',
            defaults={
                'requester': student_demo,
                'student_profile': stu_prof,
                'department': dept_cse,
                'request_type': RequestType.NOC_INTERNSHIP,
                'subject': 'NOC for 8-Week Embedded Firmware Internship at Bharath Automotive',
                'justification': 'Selected via campus Internship+PPO drive INT-2024-BAC-02. Starting next month.',
                'needed_by_date': today + timedelta(days=5),
                'status': RequestStatus.HOD_ENDORSED,
                'assigned_reviewer': hod_cse,
                'decision_remarks': 'Endorsed by HOD CSE. Verified 8th-semester attendance eligibility.',
            }
        )
        if req_created:
            RequestActionLog.objects.create(
                service_request=req1, actor=student_demo,
                from_status='', to_status=RequestStatus.SUBMITTED, comments='Submitted internship NOC request.'
            )
            RequestActionLog.objects.create(
                service_request=req1, actor=hod_cse,
                from_status=RequestStatus.SUBMITTED, to_status=RequestStatus.HOD_ENDORSED,
                comments='Endorsed by HOD CSE.'
            )
            InAppNotification.objects.create(
                recipient=student_demo,
                notification_type=NotificationType.REQUEST_UPDATE,
                title=f"Request {req1.request_code}: Endorsed by Faculty / HOD",
                message="Your internship NOC has been endorsed by HOD CSE.",
                target_url=reverse('notifications:request_detail', kwargs={'pk': req1.pk})
            )

        self.stdout.write(self.style.SUCCESS("Phase 9 Module 5 (Notices, Requests & Notifications) seeding complete!"))
