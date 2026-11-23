"""
Management command to seed Phase 8 NBA Accreditation and IQAC Data:
- Official NBA 10 Criteria and Sub-criteria for Tier-I and Tier-II
- NBA Accreditation Cycles for 2022 Scheme (12-PO framework) and 2025 Scheme (11-PO framework)
- Evidence Readiness checklist items with realistic verification states
- Generated SAR Criterion 3 Report Snapshots with official NBA tables
- Peer review sign-off workflow history
"""

from decimal import Decimal
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone
from apps.accounts.models import Role
from apps.institution.models import (
    Institution, Department, Program, AcademicYear,
    AcademicRegulationScheme, OutcomeFrameworkType
)
from apps.nba.models import (
    NBACycle, NBACriterion, NBASubCriterion, EvidenceReadinessItem,
    ReadinessStatus, SARDraftSnapshot, SARPeerReview, ReviewAction,
    SARSnapshotStatus, SARCriterionType, AccreditationTier, CycleStatus
)
from apps.nba.services.sar_engine import generate_criterion_3_payload


class Command(BaseCommand):
    help = "Seeds Phase 8 NBA Accreditation Criteria, Cycles, Readiness Checklist, and SAR Criterion 3 Snapshots"

    def handle(self, *args, **options):
        self.stdout.write("Starting Phase 8 NBA & IQAC data seeding...")

        # 1. Ensure SuperAdmin / IQAC user
        admin_user, _ = User.objects.get_or_create(
            username='admin',
            defaults={'email': 'admin@college.edu', 'is_staff': True, 'is_superuser': True}
        )
        if hasattr(admin_user, 'profile'):
            admin_user.profile.role = Role.SUPER_ADMIN
            admin_user.profile.save()

        iqac_user, _ = User.objects.get_or_create(
            username='iqac_coord',
            defaults={'email': 'iqac@college.edu', 'first_name': 'Dr. Ramesh', 'last_name': 'Babu'}
        )
        if hasattr(iqac_user, 'profile'):
            admin_user.profile.role = Role.IQAC_NBA
            admin_user.profile.save()

        # 2. Seed Official 10 NBA Criteria
        CRITERIA_DATA = [
            (1, "Vision, Mission and Program Educational Objectives", 50, "PEO definition, process, and dissemination."),
            (2, "Program Curriculum and Teaching-Learning Processes", 100, "Curriculum structure, delivery, and lab facilities."),
            (3, "Course Outcomes and Program Outcomes", 120, "CO definition, CO-PO articulation matrices, and attainment."),
            (4, "Students' Performance", 150, "Enrollment, graduation rates, academic success, and placement."),
            (5, "Faculty Information and Contributions", 200, "Student-faculty ratio, cadre ratio, retention, and research."),
            (6, "Facilities and Technical Support", 80, "Classrooms, computer centers, internet, and laboratories."),
            (7, "Continuous Improvement", 50, "Action taken on outcome gaps, academic audit, and faculty feedback."),
            (8, "First Year Academics", 50, "First year teaching faculty, outcome attainment, and basic sciences."),
            (9, "Student Support Systems", 50, "Mentoring, extracurricular activities, and career guidance."),
            (10, "Governance, Institutional Support and Financial Resources", 120, "Budget allocation, governance meetings, and library."),
        ]

        criteria_objects = {}
        for num, title, marks, desc in CRITERIA_DATA:
            crit, _ = NBACriterion.objects.update_or_create(
                criterion_number=num,
                tier=AccreditationTier.TIER_2,
                defaults={'title': title, 'max_marks': marks, 'description': desc}
            )
            criteria_objects[num] = crit

        # Seed Sub-criteria for Criterion 3
        c3 = criteria_objects[3]
        SUB_CRITERIA_C3 = [
            ("3.1", "Correlation between Courses and POs/PSOs", Decimal('20.00'), "Course Outcomes, Bloom levels, and Articulation Matrix."),
            ("3.2", "Attainment of Course Outcomes", Decimal('50.00'), "Direct (CIE + SEE) and Indirect assessment evaluation."),
            ("3.3", "Attainment of Program Outcomes and PSOs", Decimal('50.00'), "Program-level PO/PSO evaluation and gap analysis."),
        ]
        sub_c3_objs = {}
        for code, title, marks, desc in SUB_CRITERIA_C3:
            sc, _ = NBASubCriterion.objects.update_or_create(
                criterion=c3,
                code=code,
                defaults={'title': title, 'max_marks': marks, 'description': desc}
            )
            sub_c3_objs[code] = sc

        # Also add a generic sub-criterion for each other criterion
        for num in range(1, 11):
            if num != 3:
                NBASubCriterion.objects.get_or_create(
                    criterion=criteria_objects[num],
                    code=f"{num}.1",
                    defaults={'title': f"Evidence & Documentation for Criterion {num}", 'max_marks': Decimal(str(criteria_objects[num].max_marks))}
                )

        self.stdout.write(self.style.SUCCESS("  [+] Official 10 NBA Criteria & Sub-criteria configured."))

        # 3. Resolve Program, Schemes, and Academic Years
        prog = Program.objects.filter(code='BE-CSE').first()
        if not prog:
            prog = Program.objects.first()

        scheme_2022 = AcademicRegulationScheme.objects.filter(scheme_year=2022).first()
        scheme_2025 = AcademicRegulationScheme.objects.filter(scheme_year=2025).first()

        cay = AcademicYear.objects.filter(name='2024-2025').first()
        caym1 = AcademicYear.objects.filter(name='2023-2024').first()
        caym2 = AcademicYear.objects.filter(name='2022-2023').first()

        if not cay:
            cay = AcademicYear.objects.first()

        # 4. Create NBA Cycle 1: VTU 2022 Scheme (12-PO Framework)
        cycle_12po, _ = NBACycle.objects.update_or_create(
            name="B.E. CSE NBA Tier-II Accreditation (2022 Scheme, 12-PO)",
            program=prog,
            defaults={
                'tier': AccreditationTier.TIER_2,
                'scheme': scheme_2022,
                'cay_academic_year': cay,
                'cay_minus_1': caym1,
                'cay_minus_2': caym2,
                'coordinator': admin_user,
                'status': CycleStatus.UNDER_REVIEW,
                'target_submission_date': timezone.now().date() + timezone.timedelta(days=90),
            }
        )

        # 5. Create NBA Cycle 2: VTU 2025 Scheme (11-PO Framework)
        cycle_11po, _ = NBACycle.objects.update_or_create(
            name="B.E. CSE NBA Tier-II Cycle (2025 Scheme, 11-PO)",
            program=prog,
            defaults={
                'tier': AccreditationTier.TIER_2,
                'scheme': scheme_2025,
                'cay_academic_year': cay,
                'cay_minus_1': caym1,
                'cay_minus_2': caym2,
                'coordinator': admin_user,
                'status': CycleStatus.PLANNING,
                'target_submission_date': timezone.now().date() + timezone.timedelta(days=365),
            }
        )

        self.stdout.write(self.style.SUCCESS(f"  [+] Created NBA Cycles: '{cycle_12po.name}' (12-PO) & '{cycle_11po.name}' (11-PO)."))

        # 6. Seed Evidence Readiness Items for Cycle 1
        all_sub_criteria = NBASubCriterion.objects.filter(criterion__tier=AccreditationTier.TIER_2)
        for i, sc in enumerate(all_sub_criteria):
            if sc.code in ['3.1', '3.2', '3.3']:
                status = ReadinessStatus.VERIFIED
                score = 100
            elif i % 3 == 0:
                status = ReadinessStatus.VERIFIED
                score = 100
            elif i % 3 == 1:
                status = ReadinessStatus.SUBMITTED
                score = 65
            else:
                status = ReadinessStatus.IN_PROGRESS
                score = 40

            EvidenceReadinessItem.objects.update_or_create(
                cycle=cycle_12po,
                sub_criterion=sc,
                defaults={
                    'title': f"Official Evidence Folder: {sc.code} {sc.title}",
                    'is_mandatory': True,
                    'status': status,
                    'readiness_score': score,
                    'notes': f"Audited per institutional IQAC requirements for {sc.code}.",
                    'verified_by': admin_user if status == ReadinessStatus.VERIFIED else None,
                    'verified_at': timezone.now() if status == ReadinessStatus.VERIFIED else None
                }
            )

        # Seed Evidence Readiness Items for Cycle 2 (some missing to test warnings)
        for sc in all_sub_criteria:
            EvidenceReadinessItem.objects.get_or_create(
                cycle=cycle_11po,
                sub_criterion=sc,
                defaults={
                    'title': f"Evidence Requirement for {sc.code}: {sc.title}",
                    'is_mandatory': True,
                    'status': ReadinessStatus.MISSING,
                    'readiness_score': 0,
                    'notes': "Pending initial course delivery and outcome formulation."
                }
            )

        self.stdout.write(self.style.SUCCESS("  [+] Evidence Readiness checklists populated."))

        # 7. Generate SAR Criterion 3 Report Snapshot for 12-PO Cycle
        table_data, warnings, traceability = generate_criterion_3_payload(cycle_12po)
        snap1, _ = SARDraftSnapshot.objects.update_or_create(
            cycle=cycle_12po,
            criterion_type=SARCriterionType.CRITERION_3,
            version=1,
            defaults={
                'title': f"SAR Criterion 3 Official Report - {prog.code} (CAY {cay.name})",
                'status': SARSnapshotStatus.HOD_APPROVED,
                'is_locked': False,
                'table_data': table_data,
                'missing_data_warnings': warnings,
                'traceability_summary': traceability,
                'created_by': admin_user,
            }
        )

        # Add peer review endorsement
        SARPeerReview.objects.get_or_create(
            snapshot=snap1,
            reviewer=admin_user,
            reviewer_role=Role.HOD,
            action=ReviewAction.ENDORSE,
            defaults={
                'comments': "Verified Course Outcomes, Bloom levels, and CO-PO matrix correlations against approved course files. Attainment levels conform to VTU 80:20 guidelines.",
                'checklist': {'course_files_verified': True, 'rubrics_checked': True}
            }
        )

        # 8. Generate SAR Criterion 3 Report Snapshot for 11-PO Cycle
        table_data_11, warnings_11, traceability_11 = generate_criterion_3_payload(cycle_11po)
        snap2, _ = SARDraftSnapshot.objects.update_or_create(
            cycle=cycle_11po,
            criterion_type=SARCriterionType.CRITERION_3,
            version=1,
            defaults={
                'title': f"SAR Criterion 3 Report - {prog.code} (2025 Scheme 11-PO)",
                'status': SARSnapshotStatus.DRAFT,
                'is_locked': False,
                'table_data': table_data_11,
                'missing_data_warnings': warnings_11,
                'traceability_summary': traceability_11,
                'created_by': admin_user,
            }
        )

        self.stdout.write(self.style.SUCCESS("  [+] Generated SAR Criterion 3 Drafts: v1 (12-PO) & v1 (11-PO)."))
        self.stdout.write(self.style.SUCCESS("Phase 8 NBA Accreditation and IQAC Data Seeding Complete!"))
