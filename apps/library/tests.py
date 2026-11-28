"""
Automated tests for Phase 9 Module 4: Library, Laboratories & Asset Inventory.
Verifies atomic book circulation stock changes, maintenance & inventory validation,
role-based permissions, NBA Criterion 6 evidence linkage, and CSV exports.
"""

from datetime import date, timedelta
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse

from apps.accounts.models import Role
from apps.institution.models import (
    AcademicRegulationScheme, Department, Institution,
    OutcomeFrameworkType, Program
)
from apps.obe.models import NBAEvidenceRecord
from apps.library.models import (
    AssetCategory, AssetCondition, AssetItem, AssetMaintenanceLog,
    BookCirculation, CirculationStatus, Laboratory, LibraryResource,
    MaintenanceStatus, MaintenanceType, ResourceCategory,
    SafetyComplianceStatus
)


class LibraryModuleTestSuite(TestCase):
    def setUp(self):
        self.inst = Institution.objects.create(name="VTU Engineering College", code="1VA")
        self.dept = Department.objects.create(institution=self.inst, name="CSE", code="CSE")
        self.program = Program.objects.create(department=self.dept, name="B.E. CSE", code="BE-CSE")
        self.scheme = AcademicRegulationScheme.objects.create(
            name="VTU 2022 Scheme",
            scheme_year=2022,
            outcome_framework=OutcomeFrameworkType.FRAMEWORK_12_PO,
            issuing_authority="VTU Belagavi",
            source_document_title="VTU 2022 Regulations",
            verification_status="VERIFIED"
        )

        self.hod = User.objects.create_user(username='hod_lib', password='Password@123')
        self.hod.profile.role = Role.HOD
        self.hod.profile.save()

        self.faculty = User.objects.create_user(username='fac_lib', password='Password@123')
        self.faculty.profile.role = Role.FACULTY
        self.faculty.profile.save()

        self.stu1 = User.objects.create_user(username='stu1_lib', password='Password@123')
        self.stu1.profile.role = Role.STUDENT
        self.stu1.profile.save()

        self.stu2 = User.objects.create_user(username='stu2_lib', password='Password@123')
        self.stu2.profile.role = Role.STUDENT
        self.stu2.profile.save()

        self.book = LibraryResource.objects.create(
            accession_number="LIB-001",
            title="Clean Architecture",
            authors="Robert C. Martin",
            category=ResourceCategory.REFERENCE_BOOK,
            department=self.dept,
            total_copies=1,
            available_copies=1,
            unit_cost_inr=Decimal('650.00')
        )
        self.lab = Laboratory.objects.create(
            lab_code="LAB-AI-01",
            name="AI & Systems Lab",
            department=self.dept,
            room_number="C-201",
            seating_capacity=30,
            in_charge=self.faculty,
            safety_compliance_status=SafetyComplianceStatus.COMPLIANT
        )
        self.asset = AssetItem.objects.create(
            asset_tag="AST-001",
            name="GPU Server",
            category=AssetCategory.COMPUTING,
            laboratory=self.lab,
            department=self.dept,
            custodian=self.faculty,
            purchase_date=date(2024, 1, 10),
            purchase_cost_inr=Decimal('250000.00'),
            quantity=1
        )

    # --------------------------------------------------------
    # 1. Atomic Book Circulation & Validation Rules
    # --------------------------------------------------------
    def test_atomic_book_issue_and_return_and_stock_guard(self):
        due = date.today() + timedelta(days=14)
        loan = BookCirculation.issue_book(
            resource=self.book, borrower=self.stu1, due_date=due, issued_by=self.faculty
        )
        self.book.refresh_from_db()
        self.assertEqual(self.book.available_copies, 0)

        # Second issue when 0 available must raise ValidationError
        with self.assertRaises(ValidationError):
            BookCirculation.issue_book(
                resource=self.book, borrower=self.stu2, due_date=due, issued_by=self.faculty
            )

        # Returning restores available_copies
        loan.mark_returned()
        self.book.refresh_from_db()
        self.assertEqual(self.book.available_copies, 1)
        self.assertEqual(loan.status, CirculationStatus.RETURNED)

    def test_maintenance_and_resource_validation_rules(self):
        bad_book = LibraryResource(
            accession_number="LIB-BAD", title="Bad", authors="X",
            total_copies=2, available_copies=5
        )
        with self.assertRaises(ValidationError):
            bad_book.full_clean()

        bad_maint = AssetMaintenanceLog(
            asset=self.asset,
            maintenance_type=MaintenanceType.CALIBRATION,
            reported_date=date.today(),
            performed_by="Vendor",
            issue_or_scope="Calibrate",
            status=MaintenanceStatus.COMPLETED,
            completed_date=None,
            resolution_notes="",
            logged_by=self.faculty
        )
        with self.assertRaises(ValidationError):
            bad_maint.full_clean()

    # --------------------------------------------------------
    # 2. Server-Side Permissions & My-Loans Isolation
    # --------------------------------------------------------
    def test_role_permissions_and_student_loan_isolation(self):
        BookCirculation.issue_book(
            resource=self.book,
            borrower=self.stu1,
            due_date=date.today() + timedelta(days=7),
            issued_by=self.faculty
        )

        client = Client()
        # Anonymous redirected
        self.assertEqual(client.get(reverse('library:dashboard')).status_code, 302)

        # Student can browse catalogue & see only their own loans; blocked from labs/assets/circulation desk
        client.force_login(self.stu1)
        self.assertEqual(client.get(reverse('library:catalogue_list')).status_code, 200)
        resp_loans_1 = client.get(reverse('library:my_loans'))
        self.assertEqual(resp_loans_1.status_code, 200)
        self.assertContains(resp_loans_1, "LIB-001")

        self.assertEqual(client.get(reverse('library:dashboard')).status_code, 403)
        self.assertEqual(client.get(reverse('library:circulation_desk')).status_code, 403)
        self.assertEqual(client.get(reverse('library:lab_list')).status_code, 403)
        self.assertEqual(client.get(reverse('library:asset_list')).status_code, 403)

        # Student2 does NOT see Student1's loan
        client.force_login(self.stu2)
        resp_loans_2 = client.get(reverse('library:my_loans'))
        self.assertEqual(resp_loans_2.status_code, 200)
        self.assertNotContains(resp_loans_2, "LIB-001")

    # --------------------------------------------------------
    # 3. Maintenance Workflow, NBA Criterion 6 Evidence & CSV Exports
    # --------------------------------------------------------
    def test_maintenance_condition_sync_nba_evidence_and_csv(self):
        client = Client()
        client.force_login(self.hod)

        # Logging scheduled maintenance automatically updates Asset condition to UNDER_MAINTENANCE
        resp_m = client.post(reverse('library:maintenance_add'), {
            'asset': self.asset.pk,
            'maintenance_type': MaintenanceType.REPAIR,
            'reported_date': date.today().isoformat(),
            'performed_by': 'AMC Engineer',
            'cost_inr': '1500.00',
            'issue_or_scope': 'PSU replacement',
            'status': MaintenanceStatus.IN_PROGRESS,
        })
        self.assertEqual(resp_m.status_code, 302)
        self.asset.refresh_from_db()
        self.assertEqual(self.asset.condition, AssetCondition.UNDER_MAINTENANCE)

        # Link Lab to NBA Criterion 6 Evidence Vault
        client.post(reverse('library:lab_link_nba', kwargs={'pk': self.lab.pk}))
        self.lab.refresh_from_db()
        self.assertIsNotNone(self.lab.linked_evidence)
        self.assertEqual(NBAEvidenceRecord.objects.count(), 1)

        # CSV Exports
        for url_name in ['library:catalogue_export_csv', 'library:asset_export_csv']:
            resp = client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp['Content-Type'], 'text/csv')
