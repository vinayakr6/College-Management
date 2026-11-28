"""
Management command to seed synthetic Training, Internships & Placements data.
"""

from datetime import timedelta
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone

from apps.institution.models import AcademicYear, Department, Program
from apps.students.models import StudentProfile
from apps.placements.models import (
    ApplicationStatus, DriveStatus, DriveType, InternshipStatus,
    PartnerTier, PlacementApplication, PlacementDrive, RecruitingPartner,
    StudentInternship, TrainingProgram, TrainingStatus
)


class Command(BaseCommand):
    help = "Seeds synthetic Phase 9 Recruiting Partners, Placement Drives, Offers, Internships & Trainings"

    def handle(self, *args, **options):
        self.stdout.write("Starting Phase 9 Module 3 (Training, Internships & Placements) seeding...")

        hod_cse, _ = User.objects.get_or_create(username='hod_cse')
        faculty_vr, _ = User.objects.get_or_create(username='faculty_vr')
        iqac_coord, _ = User.objects.get_or_create(username='iqac_coord')

        ay = AcademicYear.objects.filter(is_current=True).first() or AcademicYear.objects.first()
        dept_cse = Department.objects.filter(code='CSE').first() or Department.objects.first()
        prog_cse = Program.objects.filter(code='BE-CSE').first() or Program.objects.first()

        if not (ay and prog_cse):
            self.stdout.write(self.style.WARNING("Prerequisite institution records missing."))
            return

        today = timezone.localdate()

        # 1. Recruiting Partners
        partner1, _ = RecruitingPartner.objects.update_or_create(
            name="CloudScale Systems India Pvt. Ltd.",
            defaults={
                'industry_sector': 'Cloud Infrastructure & AI',
                'partner_tier': PartnerTier.PRODUCT,
                'website': 'https://cloudscale.example.edu',
                'hr_contact_name': 'Priya Nair',
                'hr_contact_email': 'talent@cloudscale.example.edu',
                'is_active': True,
            }
        )
        partner2, _ = RecruitingPartner.objects.update_or_create(
            name="Bharath Automotive Controls Ltd.",
            defaults={
                'industry_sector': 'Embedded Systems & EV',
                'partner_tier': PartnerTier.CORE_ENG,
                'hr_contact_name': 'Karthik Rao',
                'hr_contact_email': 'campus@bharathauto.example.edu',
                'is_active': True,
            }
        )

        # 2. Placement & Internship Drives
        drv1, _ = PlacementDrive.objects.update_or_create(
            drive_code='PLC-2024-CLD-01',
            defaults={
                'company': partner1,
                'academic_year': ay,
                'drive_type': DriveType.FULL_TIME,
                'job_role': 'Associate Software Development Engineer',
                'package_lpa': Decimal('11.50'),
                'min_cgpa_cutoff': Decimal('7.50'),
                'application_deadline': today + timedelta(days=7),
                'drive_date': today + timedelta(days=14),
                'status': DriveStatus.APPLICATIONS_OPEN,
                'coordinator': iqac_coord,
                'description': 'Online coding test followed by 2 technical interviews and HR round.',
            }
        )
        drv1.eligible_programs.add(prog_cse)

        drv2, _ = PlacementDrive.objects.update_or_create(
            drive_code='INT-2024-BAC-02',
            defaults={
                'company': partner2,
                'academic_year': ay,
                'drive_type': DriveType.INTERNSHIP_PPO,
                'job_role': 'Embedded Firmware Intern (PPO Track)',
                'package_lpa': Decimal('8.00'),
                'stipend_inr': Decimal('28000.00'),
                'min_cgpa_cutoff': Decimal('6.50'),
                'application_deadline': today - timedelta(days=15),
                'drive_date': today - timedelta(days=10),
                'status': DriveStatus.COMPLETED,
                'coordinator': faculty_vr,
                'description': '6-month final semester internship with conversion review.',
            }
        )
        drv2.eligible_programs.add(prog_cse)

        # 3. Sample Student Application, Offer & Internship
        stu = StudentProfile.objects.first()
        if stu:
            PlacementApplication.objects.update_or_create(
                drive=drv2,
                student=stu,
                defaults={
                    'reported_cgpa': Decimal('8.45'),
                    'status': ApplicationStatus.ACCEPTED,
                    'offered_ctc_lpa': Decimal('8.00'),
                    'offer_letter_ref': 'BAC-PPO-2024-109',
                    'verified_by': hod_cse,
                    'verified_at': timezone.now(),
                    'remarks': 'Verified offer uploaded by Placement Cell.'
                }
            )
            StudentInternship.objects.update_or_create(
                student=stu,
                organization_name='Bharath Automotive Controls Ltd.',
                academic_year=ay,
                defaults={
                    'domain': 'AUTOSAR & CAN-Bus Embedded Firmware',
                    'external_mentor': 'Raghavendra M., Staff Firmware Engineer',
                    'faculty_mentor': faculty_vr,
                    'start_date': today - timedelta(days=60),
                    'end_date': today - timedelta(days=4),
                    'duration_weeks': 8,
                    'stipend_inr': Decimal('28000.00'),
                    'report_submitted': True,
                    'status': InternshipStatus.EVALUATED,
                    'evaluation_score': Decimal('92.00'),
                    'evaluation_remarks': 'Delivered RTOS driver validation report & viva presentation.',
                }
            )

        # 4. Pre-Placement Trainings
        TrainingProgram.objects.update_or_create(
            title='120-Hour DSA, System Design & Mock Interview Bootcamp',
            academic_year=ay,
            defaults={
                'department': dept_cse,
                'trainer_or_vendor': 'Dept Placement Readiness Cell & Alumni Panel',
                'focus_area': 'Algorithms, SQL, System Design & Technical Mock Interviews',
                'start_date': today - timedelta(days=40),
                'end_date': today - timedelta(days=12),
                'participants_count': 115,
                'status': TrainingStatus.COMPLETED,
                'coordinator': faculty_vr,
                'notes': 'Conducted 3 mock coding rounds and 2 alumni interview panels.',
            }
        )

        self.stdout.write(self.style.SUCCESS("Phase 9 Module 3 (Training, Internships & Placements) seeding complete!"))
