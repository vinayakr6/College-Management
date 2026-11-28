"""
Management command to seed synthetic Library Catalogue, Book Circulation,
Laboratories, Asset Inventory, Maintenance Logs & Lab Utilization Sessions.
"""

from datetime import date, timedelta
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone

from apps.institution.models import Department
from apps.library.models import (
    AssetCategory, AssetCondition, AssetItem, AssetMaintenanceLog,
    BookCirculation, CirculationStatus, LabUtilizationLog, Laboratory,
    LibraryResource, MaintenanceStatus, MaintenanceType, ResourceCategory,
    SafetyComplianceStatus
)


class Command(BaseCommand):
    help = "Seeds synthetic Phase 9 Library, Laboratories & Asset Inventory data"

    def handle(self, *args, **options):
        self.stdout.write("Starting Phase 9 Module 4 (Library, Labs & Assets) seeding...")

        hod_cse, _ = User.objects.get_or_create(username='hod_cse')
        faculty_vr, _ = User.objects.get_or_create(username='faculty_vr')
        student_demo, _ = User.objects.get_or_create(username='student_demo')
        dept_cse = Department.objects.filter(code='CSE').first() or Department.objects.first()

        if not dept_cse:
            self.stdout.write(self.style.WARNING("Prerequisite Department missing."))
            return

        today = timezone.localdate()

        # 1. Library Resources
        res1, _ = LibraryResource.objects.update_or_create(
            accession_number='LIB-CSE-101',
            defaults={
                'title': 'Operating System Concepts (10th Edition)',
                'authors': 'Abraham Silberschatz, Peter B. Galvin, Greg Gagne',
                'publisher': 'Wiley',
                'isbn_issn': '978-1-119-45633-9',
                'category': ResourceCategory.TEXTBOOK,
                'department': dept_cse,
                'shelf_location': 'Rack B-12',
                'total_copies': 10,
                'available_copies': 9,
                'unit_cost_inr': Decimal('895.00'),
            }
        )
        LibraryResource.objects.update_or_create(
            accession_number='LIB-CSE-204',
            defaults={
                'title': 'Designing Data-Intensive Applications',
                'authors': 'Martin Kleppmann',
                'publisher': "O'Reilly Media",
                'isbn_issn': '978-1-449-37332-0',
                'category': ResourceCategory.REFERENCE_BOOK,
                'department': dept_cse,
                'shelf_location': 'Reference Bay R-04',
                'total_copies': 4,
                'available_copies': 4,
                'unit_cost_inr': Decimal('1450.00'),
            }
        )

        if not BookCirculation.objects.filter(resource=res1, borrower=student_demo).exists():
            BookCirculation.objects.create(
                resource=res1,
                borrower=student_demo,
                issue_date=today - timedelta(days=5),
                due_date=today + timedelta(days=9),
                status=CirculationStatus.ISSUED,
                issued_by=faculty_vr,
                remarks='Semester 5 Core Reference'
            )

        # 2. Laboratories
        lab_ai, _ = Laboratory.objects.update_or_create(
            lab_code='LAB-CSE-AI',
            defaults={
                'name': 'Artificial Intelligence & Edge Computing Laboratory',
                'department': dept_cse,
                'room_number': 'Block C - 304',
                'seating_capacity': 36,
                'in_charge': faculty_vr,
                'safety_compliance_status': SafetyComplianceStatus.COMPLIANT,
                'last_safety_audit_date': today - timedelta(days=25),
                'safety_notes': 'CO2 fire extinguishers verified, UPS earthing resistance < 1.2 ohm, emergency exit clear.',
            }
        )
        lab_net, _ = Laboratory.objects.update_or_create(
            lab_code='LAB-CSE-NET',
            defaults={
                'name': 'Computer Networks & Cybersecurity Lab',
                'department': dept_cse,
                'room_number': 'Block C - 308',
                'seating_capacity': 30,
                'in_charge': hod_cse,
                'safety_compliance_status': SafetyComplianceStatus.COMPLIANT,
                'last_safety_audit_date': today - timedelta(days=18),
                'safety_notes': 'Rack grounding & surge protection checked.',
            }
        )

        # 3. Asset Items
        asset1, _ = AssetItem.objects.update_or_create(
            asset_tag='AST-CSE-GPU-01',
            defaults={
                'name': 'NVIDIA DGX / Multi-GPU Deep Learning Workstation',
                'category': AssetCategory.COMPUTING,
                'laboratory': lab_ai,
                'department': dept_cse,
                'custodian': faculty_vr,
                'serial_number': 'NV-DGX-2024-8812',
                'purchase_date': date(2024, 2, 15),
                'purchase_cost_inr': Decimal('450000.00'),
                'warranty_expiry_date': date(2027, 2, 14),
                'condition': AssetCondition.OPERATIONAL,
                'quantity': 2,
                'specifications': 'Dual Xeon, 256GB ECC RAM, Dual RTX A6000 GPUs.'
            }
        )
        asset2, _ = AssetItem.objects.update_or_create(
            asset_tag='AST-CSE-NET-12',
            defaults={
                'name': 'Cisco Catalyst Managed L3 Switch & Firewall Rack',
                'category': AssetCategory.LAB_EQUIPMENT,
                'laboratory': lab_net,
                'department': dept_cse,
                'custodian': hod_cse,
                'serial_number': 'CSC-9300-4410',
                'purchase_date': date(2023, 8, 10),
                'purchase_cost_inr': Decimal('185000.00'),
                'condition': AssetCondition.OPERATIONAL,
                'quantity': 1,
                'specifications': '48-port PoE+ managed switch with VLAN/ACL support.'
            }
        )

        # 4. Maintenance Log & Lab Utilization
        AssetMaintenanceLog.objects.get_or_create(
            asset=asset1,
            maintenance_type=MaintenanceType.PREVENTIVE,
            reported_date=today - timedelta(days=14),
            defaults={
                'completed_date': today - timedelta(days=13),
                'performed_by': 'Campus Systems AMC Team',
                'cost_inr': Decimal('4500.00'),
                'issue_or_scope': 'Thermal paste check, dust filter clean, CUDA driver diagnostics.',
                'resolution_notes': 'All thermal sensors nominal under 4-hour burn-in stress test.',
                'status': MaintenanceStatus.COMPLETED,
                'logged_by': faculty_vr,
            }
        )
        LabUtilizationLog.objects.get_or_create(
            laboratory=lab_ai,
            session_date=today - timedelta(days=2),
            activity_description='Sem 5 Machine Learning Lab Batch A (CO2 & CO3 Experiments)',
            defaults={
                'hours_used': Decimal('3.0'),
                'student_count': 32,
                'safety_briefing_confirmed': True,
                'logged_by': faculty_vr,
            }
        )

        self.stdout.write(self.style.SUCCESS("Phase 9 Module 4 (Library, Labs & Assets) seeding complete!"))
