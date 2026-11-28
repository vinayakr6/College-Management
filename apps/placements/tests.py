"""
Automated tests for Phase 9 Module 3: Training, Internships & Placements.
Verifies CGPA & program eligibility checks, internship report/evaluation rules,
role & record-level access isolation, NBA Criterion 4 evidence promotion, and CSV exports.
"""

from datetime import date, timedelta
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse

from apps.accounts.models import Role
from apps.institution.models import (
    AcademicRegulationScheme, AcademicYear, Cohort, Department, Institution,
    OutcomeFrameworkType, Program
)
from apps.obe.models import NBAEvidenceRecord
from apps.students.models import StudentProfile
from apps.placements.models import (
    ApplicationStatus, DriveStatus, DriveType, InternshipStatus,
    PartnerTier, PlacementApplication, PlacementDrive, RecruitingPartner,
    StudentInternship, TrainingProgram, TrainingStatus
)


class PlacementsModuleTestSuite(TestCase):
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
            program=self.prog_cse,
            name="2022 CSE Batch",
            expected_graduation_year=2026,
            regulation_scheme=self.scheme,
            admission_academic_year=self.ay
        )
        self.cohort_ece = Cohort.objects.create(
            program=self.prog_ece,
            name="2022 ECE Batch",
            expected_graduation_year=2026,
            regulation_scheme=self.scheme,
            admission_academic_year=self.ay
        )

        # Users
        self.hod = User.objects.create_user(username='hod_plc', password='Password@123')
        self.hod.profile.role = Role.HOD
        self.hod.profile.save()

        self.faculty = User.objects.create_user(username='fac_plc', password='Password@123')
        self.faculty.profile.role = Role.FACULTY
        self.faculty.profile.save()

        self.stu1_user = User.objects.create_user(username='stu1_plc', password='Password@123')
        self.stu1_user.profile.role = Role.STUDENT
        self.stu1_user.profile.save()
        self.stu1 = StudentProfile.objects.create(
            user=self.stu1_user, usn="1VA22CS001", program=self.prog_cse,
            cohort=self.cohort_cse, admission_date=date(2022, 9, 1)
        )

        self.stu2_user = User.objects.create_user(username='stu2_plc', password='Password@123')
        self.stu2_user.profile.role = Role.STUDENT
        self.stu2_user.profile.save()
        self.stu2 = StudentProfile.objects.create(
            user=self.stu2_user, usn="1VA22EC001", program=self.prog_ece,
            cohort=self.cohort_ece, admission_date=date(2022, 9, 1)
        )

        # Partner & Drive restricted to BE-CSE with min CGPA 7.50
        self.partner = RecruitingPartner.objects.create(
            name="CloudScale Tech", industry_sector="Cloud", partner_tier=PartnerTier.PRODUCT
        )
        self.drive = PlacementDrive.objects.create(
            drive_code="PLC-2024-01",
            company=self.partner,
            academic_year=self.ay,
            drive_type=DriveType.FULL_TIME,
            job_role="SDE-1",
            package_lpa=Decimal('12.00'),
            min_cgpa_cutoff=Decimal('7.50'),
            application_deadline=date.today() + timedelta(days=5),
            drive_date=date.today() + timedelta(days=10),
            status=DriveStatus.APPLICATIONS_OPEN,
            coordinator=self.faculty
        )
        self.drive.eligible_programs.add(self.prog_cse)

        self.internship = StudentInternship.objects.create(
            student=self.stu1,
            academic_year=self.ay,
            organization_name="CloudScale Tech",
            domain="Kubernetes Operators",
            faculty_mentor=self.faculty,
            start_date=date(2024, 6, 1),
            end_date=date(2024, 7, 31),
            duration_weeks=8,
            report_submitted=True,
            status=InternshipStatus.COMPLETED
        )

    # --------------------------------------------------------
    # 1. Domain & Eligibility Validations
    # --------------------------------------------------------
    def test_application_cgpa_and_program_eligibility_validation(self):
        # Low CGPA blocked
        low_cgpa_app = PlacementApplication(
            drive=self.drive, student=self.stu1, reported_cgpa=Decimal('6.90')
        )
        with self.assertRaises(ValidationError) as ctx1:
            low_cgpa_app.full_clean()
        self.assertIn('reported_cgpa', ctx1.exception.message_dict)

        # Ineligible program (BE-ECE applying to BE-CSE only drive) blocked
        wrong_prog_app = PlacementApplication(
            drive=self.drive, student=self.stu2, reported_cgpa=Decimal('9.10')
        )
        with self.assertRaises(ValidationError) as ctx2:
            wrong_prog_app.full_clean()
        self.assertIn('student', ctx2.exception.message_dict)

        # Valid application passes
        valid_app = PlacementApplication(
            drive=self.drive, student=self.stu1, reported_cgpa=Decimal('8.50')
        )
        valid_app.full_clean()

    def test_internship_evaluation_requires_report_and_dates(self):
        unsubmitted = StudentInternship(
            student=self.stu2,
            academic_year=self.ay,
            organization_name="ChipCo",
            domain="VLSI",
            start_date=date(2024, 6, 1),
            end_date=date(2024, 7, 15),
            duration_weeks=6,
            report_submitted=False,
            status=InternshipStatus.EVALUATED,
            evaluation_score=Decimal('85.00')
        )
        with self.assertRaises(ValidationError):
            unsubmitted.full_clean()

    # --------------------------------------------------------
    # 2. Role & Record-Level Access Control
    # --------------------------------------------------------
    def test_role_and_record_level_authorization(self):
        client = Client()

        # Anonymous redirected
        self.assertEqual(client.get(reverse('placements:dashboard')).status_code, 302)

        # Student1 blocked from institutional analytics dashboard & partner creation
        client.force_login(self.stu1_user)
        self.assertEqual(client.get(reverse('placements:dashboard')).status_code, 403)
        self.assertEqual(client.get(reverse('placements:partner_add')).status_code, 403)

        # Student1 CAN view drives, apply if eligible, and view their own internship
        self.assertEqual(client.get(reverse('placements:drive_list')).status_code, 200)
        self.assertEqual(
            client.get(reverse('placements:internship_detail', kwargs={'pk': self.internship.pk})).status_code,
            200
        )

        # Student1 CANNOT self-evaluate their internship (403)
        resp_self_eval = client.post(
            reverse('placements:internship_evaluate', kwargs={'pk': self.internship.pk}),
            {'status': InternshipStatus.EVALUATED, 'report_submitted': 'on', 'evaluation_score': '100'}
        )
        self.assertEqual(resp_self_eval.status_code, 403)

        # Record-level isolation: Student2 CANNOT view Student1's internship record (403)
        client.force_login(self.stu2_user)
        self.assertEqual(
            client.get(reverse('placements:internship_detail', kwargs={'pk': self.internship.pk})).status_code,
            403
        )

    # --------------------------------------------------------
    # 3. Student Apply Flow, Offer Verification, NBA Evidence & CSV
    # --------------------------------------------------------
    def test_student_apply_offer_verification_nba_linkage_and_csv(self):
        client = Client()

        # Student1 applies to drive via web view
        client.force_login(self.stu1_user)
        resp_apply = client.post(
            reverse('placements:drive_apply', kwargs={'pk': self.drive.pk}),
            {'reported_cgpa': '8.65', 'remarks': 'Finalist at Smart India Hackathon'}
        )
        self.assertEqual(resp_apply.status_code, 302)
        app = PlacementApplication.objects.get(drive=self.drive, student=self.stu1)
        self.assertEqual(app.status, ApplicationStatus.APPLIED)

        # HOD records verified offer + evaluates internship + promotes both to NBA Criterion 4 Evidence
        client.force_login(self.hod)
        client.post(
            reverse('placements:application_update', kwargs={'pk': app.pk}),
            {'status': ApplicationStatus.ACCEPTED, 'offered_ctc_lpa': '12.00', 'offer_letter_ref': 'CLD-2024-99'}
        )
        app.refresh_from_db()
        self.assertEqual(app.status, ApplicationStatus.ACCEPTED)
        self.assertEqual(app.verified_by, self.hod)

        client.post(
            reverse('placements:internship_evaluate', kwargs={'pk': self.internship.pk}),
            {'status': InternshipStatus.EVALUATED, 'report_submitted': 'on', 'evaluation_score': '94.00', 'evaluation_remarks': 'Strong work.'}
        )
        self.internship.refresh_from_db()
        self.assertEqual(self.internship.status, InternshipStatus.EVALUATED)

        client.post(reverse('placements:link_nba_evidence', kwargs={'source_type': 'drive', 'pk': self.drive.pk}))
        client.post(reverse('placements:link_nba_evidence', kwargs={'source_type': 'internship', 'pk': self.internship.pk}))
        self.assertEqual(NBAEvidenceRecord.objects.count(), 2)

        # CSV Exports
        for url_name in ['placements:offers_export_csv', 'placements:internships_export_csv']:
            resp = client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp['Content-Type'], 'text/csv')
            self.assertIn(b'1VA22CS001', resp.content)
