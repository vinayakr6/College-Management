"""
Management command to seed synthetic Research, Grants/Consultancy,
Patents, and Scheme-Aware Student Capstone Projects data.
"""

from datetime import date
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone

from apps.accounts.models import Role
from apps.institution.models import (
    AcademicRegulationScheme, AcademicYear, Department,
    OutcomeFrameworkType, Program
)
from apps.students.models import StudentProfile
from apps.research.models import (
    EngagementType, GrantStatus, PatentRecord, PatentStatus, ProjectCategory,
    ProjectStatus, PublicationStatus, PublicationType,
    ResearchGrantConsultancy, ResearchPublication, StudentProject,
    StudentProjectMember
)


class Command(BaseCommand):
    help = "Seeds synthetic Phase 9 Research publications, grants, patents, and student projects"

    def handle(self, *args, **options):
        self.stdout.write("Starting Phase 9 Module 2 (Research & Innovation) seeding...")

        hod_cse, _ = User.objects.get_or_create(username='hod_cse')
        faculty_vr, _ = User.objects.get_or_create(username='faculty_vr')
        iqac_coord, _ = User.objects.get_or_create(username='iqac_coord')

        ay = AcademicYear.objects.filter(is_current=True).first() or AcademicYear.objects.first()
        dept_cse = Department.objects.filter(code='CSE').first() or Department.objects.first()
        prog_cse = Program.objects.filter(code='BE-CSE').first() or Program.objects.first()
        scheme_2022 = AcademicRegulationScheme.objects.filter(outcome_framework=OutcomeFrameworkType.FRAMEWORK_12_PO).first()
        scheme_2025 = AcademicRegulationScheme.objects.filter(outcome_framework=OutcomeFrameworkType.FRAMEWORK_11_PO).first()

        if not (ay and dept_cse and prog_cse and scheme_2022):
            self.stdout.write(self.style.WARNING("Prerequisite institution records missing. Run seed_institution_data first."))
            return

        # 1. Publications
        ResearchPublication.objects.update_or_create(
            title='Adaptive Federated Learning for Low-Power Edge IoT Telemetry in Rural Healthcare',
            defaults={
                'publication_type': PublicationType.JOURNAL_SCI,
                'journal_or_conference_name': 'IEEE Internet of Things Journal',
                'issn_isbn': '2327-4662',
                'doi_or_url': '10.1109/JIOT.2024.3391201',
                'academic_year': ay,
                'department': dept_cse,
                'lead_author': hod_cse,
                'co_authors_text': 'Prof. Vikram Reddy, Ananya R. (Student)',
                'publication_date': date(2024, 9, 12),
                'volume_issue_pages': 'Vol. 11, Issue 18, pp. 29110-29124',
                'indexing': 'SCIE (Q1)',
                'citation_count': 14,
                'status': PublicationStatus.VERIFIED,
                'verified_by': iqac_coord,
                'verified_at': timezone.now(),
            }
        )
        ResearchPublication.objects.update_or_create(
            title='Automated Bloom Taxonomy Auditing for Outcome-Based Question Banks',
            defaults={
                'publication_type': PublicationType.CONFERENCE_INT,
                'journal_or_conference_name': 'IEEE International Conference on Engineering Education (ICEE)',
                'issn_isbn': '978-1-6654-8821-0',
                'doi_or_url': '10.1109/ICEE.2024.1045123',
                'academic_year': ay,
                'department': dept_cse,
                'lead_author': faculty_vr,
                'co_authors_text': 'Dr. Ramesh Babu',
                'publication_date': date(2024, 11, 4),
                'indexing': 'Scopus / IEEE Xplore',
                'citation_count': 5,
                'status': PublicationStatus.PUBLISHED,
            }
        )

        # 2. Grants & Consultancy
        ResearchGrantConsultancy.objects.update_or_create(
            project_code='VGST-KFIST-2024-CSE',
            defaults={
                'title': 'Centre of Excellence in Edge AI & TinyML Systems',
                'engagement_type': EngagementType.SPONSORED_GRANT,
                'funding_agency': 'Karnataka Science & Technology Promotion Society (VGST)',
                'academic_year': ay,
                'department': dept_cse,
                'principal_investigator': hod_cse,
                'co_investigators': 'Prof. Vikram Reddy',
                'sanctioned_amount_inr': Decimal('1500000.00'),
                'amount_received_inr': Decimal('900000.00'),
                'start_date': date(2024, 6, 1),
                'status': GrantStatus.ONGOING,
                'deliverables_summary': 'Edge AI lab hardware procured; 2 student cohorts trained.',
                'approved_by': iqac_coord,
            }
        )
        ResearchGrantConsultancy.objects.update_or_create(
            project_code='CONS-IND-2024-09',
            defaults={
                'title': 'Predictive Maintenance Telemetry Pipeline for CNC Machining',
                'engagement_type': EngagementType.CONSULTANCY,
                'funding_agency': 'Bharath Precision Systems Pvt. Ltd., Peenya',
                'academic_year': ay,
                'department': dept_cse,
                'principal_investigator': faculty_vr,
                'sanctioned_amount_inr': Decimal('325000.00'),
                'amount_received_inr': Decimal('325000.00'),
                'start_date': date(2024, 4, 10),
                'end_date': date(2024, 10, 20),
                'status': GrantStatus.COMPLETED,
                'deliverables_summary': 'Deployed anomaly detection dashboard reducing unplanned spindle downtime by 18%.',
                'approved_by': hod_cse,
            }
        )

        # 3. Patents
        PatentRecord.objects.update_or_create(
            application_number='202441056789',
            defaults={
                'title': 'Low-Latency Smart Irrigation Valve Controller Using LoRaWAN Mesh',
                'academic_year': ay,
                'department': dept_cse,
                'lead_inventor': faculty_vr,
                'inventors_list': 'Prof. Vikram Reddy, Dr. Meera Kulkarni, Rahul K. (Student)',
                'filing_date': date(2024, 7, 22),
                'publication_date': date(2024, 9, 6),
                'patent_office': 'Indian Patent Office (Chennai)',
                'status': PatentStatus.PUBLISHED,
                'abstract': 'Hardware-software co-design minimizing battery duty cycle for rural agricultural deployments.',
            }
        )

        # 4. Student Projects (12-PO + 11-PO Coexistence)
        pr_12, _ = StudentProject.objects.update_or_create(
            project_code='PRJ-22CS81-01',
            defaults={
                'title': 'Autonomous Campus Wheelchair Navigation via Monocular SLAM',
                'category': ProjectCategory.MAJOR_CAPSTONE,
                'academic_year': ay,
                'program': prog_cse,
                'scheme': scheme_2022,
                'guide': faculty_vr,
                'external_industry_mentor': 'Suresh Menon, Senior Robotics Engineer',
                'domain_area': 'Computer Vision & Robotics',
                'abstract': 'Indoor assistive navigation system respecting dynamic obstacles with real-time obstacle avoidance.',
                'target_po_codes': 'PO1, PO2, PO3, PO5, PO9, PO12',
                'status': ProjectStatus.EVALUATED,
                'evaluation_score': Decimal('91.50'),
                'evaluation_remarks': 'Strong hardware validation and lifetime-learning documentation (PO12 verified).',
                'approved_by': hod_cse,
            }
        )
        stu = StudentProfile.objects.first()
        if stu:
            StudentProjectMember.objects.get_or_create(
                project=pr_12, student=stu, defaults={'role_in_team': 'Team Lead & SLAM Engineer'}
            )

        if scheme_2025:
            StudentProject.objects.update_or_create(
                project_code='PRJ-25CS-01',
                defaults={
                    'title': 'Multilingual Kannada-English Academic Doubt Resolver (Mini Project)',
                    'category': ProjectCategory.MINI_PROJECT,
                    'academic_year': ay,
                    'program': prog_cse,
                    'scheme': scheme_2025,
                    'guide': hod_cse,
                    'domain_area': 'Natural Language Processing',
                    'abstract': 'Retrieval-augmented assistant scoped to VTU 2025 scheme lecture notes.',
                    'target_po_codes': 'PO1, PO3, PO5, PO9, PO11',
                    'status': ProjectStatus.IN_PROGRESS,
                }
            )

        self.stdout.write(self.style.SUCCESS("Phase 9 Module 2 (Research & Innovation) seeding complete!"))
