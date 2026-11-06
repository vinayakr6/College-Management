"""
Management command to create standard role groups and safe synthetic initial users for local testing.
"""

from django.core.management.base import BaseCommand
from django.contrib.auth.models import User, Group
from apps.accounts.models import Role, UserProfile, AuditEvent


class Command(BaseCommand):
    help = 'Seeds standard institutional role groups and synthetic development accounts.'

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("Initializing standard groups and synthetic users..."))

        # 1. Create standard Groups corresponding to Role choices
        for role_key, role_label in Role.choices:
            group, created = Group.objects.get_or_create(name=role_label)
            if created:
                self.stdout.write(f"  Created Group: '{role_label}'")

        # 2. Seed synthetic user definitions
        synthetic_users = [
            {
                'username': 'admin',
                'email': 'admin@vtu-college.edu',
                'first_name': 'System',
                'last_name': 'Administrator',
                'is_staff': True,
                'is_superuser': True,
                'role': Role.SUPER_ADMIN,
                'id_code': 'ADM-001',
                'dept': 'Institutional Computing Cell'
            },
            {
                'username': 'principal',
                'email': 'principal@vtu-college.edu',
                'first_name': 'Dr. Suresh',
                'last_name': 'Kumar',
                'is_staff': True,
                'is_superuser': False,
                'role': Role.PRINCIPAL,
                'id_code': 'EMP-PRIN-01',
                'dept': 'Principal Office'
            },
            {
                'username': 'hod_cse',
                'email': 'hod.cse@vtu-college.edu',
                'first_name': 'Dr. Ramesh',
                'last_name': 'Babu',
                'is_staff': True,
                'is_superuser': False,
                'role': Role.HOD,
                'id_code': 'EMP-CSE-001',
                'dept': 'Computer Science & Engineering'
            },
            {
                'username': 'faculty_vr',
                'email': 'faculty.vr@vtu-college.edu',
                'first_name': 'Prof. V.',
                'last_name': 'Ramesh',
                'is_staff': True,
                'is_superuser': False,
                'role': Role.FACULTY,
                'id_code': 'EMP-CSE-012',
                'dept': 'Computer Science & Engineering'
            },
            {
                'username': 'exam_cell',
                'email': 'coe@vtu-college.edu',
                'first_name': 'Controller of',
                'last_name': 'Examinations',
                'is_staff': True,
                'is_superuser': False,
                'role': Role.EXAM_CELL,
                'id_code': 'EMP-EXAM-01',
                'dept': 'Examination Cell'
            },
            {
                'username': 'iqac_coord',
                'email': 'iqac@vtu-college.edu',
                'first_name': 'Dr. Anitha',
                'last_name': 'Sharma',
                'is_staff': True,
                'is_superuser': False,
                'role': Role.IQAC_NBA,
                'id_code': 'EMP-IQAC-01',
                'dept': 'Internal Quality Assurance Cell'
            },
            {
                'username': 'student_demo',
                'email': 'student.demo@vtu-college.edu',
                'first_name': 'Kavya',
                'last_name': 'Natarajan',
                'is_staff': False,
                'is_superuser': False,
                'role': Role.STUDENT,
                'id_code': '1VA22CS045',
                'dept': 'Computer Science & Engineering'
            },
            {
                'username': 'auditor',
                'email': 'auditor@vtu-college.edu',
                'first_name': 'Academic',
                'last_name': 'Auditor',
                'is_staff': True,
                'is_superuser': False,
                'role': Role.AUDITOR,
                'id_code': 'EXT-AUD-01',
                'dept': 'NBA External Audit Panel'
            },
        ]

        default_password = 'CollegeAdmin@2026'

        for user_data in synthetic_users:
            username = user_data['username']
            user, created = User.objects.get_or_create(username=username)
            user.email = user_data['email']
            user.first_name = user_data['first_name']
            user.last_name = user_data['last_name']
            user.is_staff = user_data['is_staff']
            user.is_superuser = user_data['is_superuser']
            user.set_password(default_password)
            user.save()

            # Ensure profile has correct role and department metadata
            profile, _ = UserProfile.objects.get_or_create(user=user)
            profile.role = user_data['role']
            profile.employee_or_usn = user_data['id_code']
            profile.department_name = user_data['dept']
            profile.save()

            status_str = "Created" if created else "Updated"
            self.stdout.write(f"  {status_str} User: '{username}' [Role: {profile.get_role_display()}]")

        # 3. Write audit log
        AuditEvent.log(
            action='INITIAL_SYSTEM_SEED',
            user=None,
            details=f"Synthetic seed completed with {len(synthetic_users)} users."
        )

        self.stdout.write(self.style.SUCCESS(
            "\nInitial setup complete! All synthetic users have password: 'CollegeAdmin@2026'"
        ))
