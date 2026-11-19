"""
Management command to seed realistic Phase 5 synthetic data:
- Versioned CIE Assessment Policies (VTU 2022 & 2025 schemes, plus global default)
- Versioned VTU 10-point Grading Policies
- Assessment Components (IA-1, IA-2, IA-3, AAT-1) for active CourseOfferings
- Student Assessment Marks with absent handling
- Course CIE Consolidations (scaled CIE tests + AAT, attendance cross-checking)
- Examination Sessions (Regular VTU Odd Semester Exams)
- Semester End Examination (SEE) Results with automated grade computation
- Moderation Revision Log showing immutable version incrementing
- Publication of examination results for student grade cards
"""

from datetime import date, timedelta
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone
from apps.institution.models import AcademicYear, Semester, AcademicRegulationScheme
from apps.academics.models import CourseOffering
from apps.students.models import StudentProfile, StudentCourseEnrollment
from apps.attendance.models import ClassSession, AttendanceRecord, AttendancePolicy, AttendanceStatus, SessionStatus
from apps.assessment.models import (
    AssessmentSchemePolicy, AssessmentComponent, StudentAssessmentMark,
    CourseCIEConsolidation, ComponentType, CIEStatus, TestAggregationRule
)
from apps.examinations.models import (
    ExaminationSession, GradingPolicy, CourseExamResult,
    ResultRevisionLog, ResultPublicationState, ResultStatus, ExamType
)


class Command(BaseCommand):
    help = "Seed realistic Phase 5 data (Assessment Policies, CIE Marks, Grading, SEE Results, Moderations)"

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("Seeding Phase 5 Assessment & Examination data..."))

        admin_user = User.objects.filter(username='admin').first() or User.objects.first()
        ay = AcademicYear.objects.filter(is_current=True).first() or AcademicYear.objects.first()
        if not ay:
            self.stdout.write(self.style.ERROR("No Academic Year found. Run Phase 2/3/4 seeds first."))
            return

        scheme_2022 = AcademicRegulationScheme.objects.filter(scheme_year=2022).first()
        scheme_2025 = AcademicRegulationScheme.objects.filter(scheme_year=2025).first()

        # -------------------------------------------------------------
        # 1. Assessment Policies
        # -------------------------------------------------------------
        self.stdout.write("  Creating versioned Assessment CIE Policies...")
        if scheme_2022:
            p2022, _ = AssessmentSchemePolicy.objects.get_or_create(
                scheme=scheme_2022,
                version=1,
                defaults={
                    'name': 'VTU 2022 Scheme CIE Regulations',
                    'effective_from': date(2022, 8, 1),
                    'max_cie_marks': Decimal('50.00'),
                    'min_cie_passing_marks': Decimal('20.00'),
                    'test_aggregation_rule': TestAggregationRule.BEST_2_OF_3,
                    'max_test_component_marks': Decimal('30.00'),
                    'max_aat_component_marks': Decimal('20.00'),
                    'is_active': True,
                }
            )

        if scheme_2025:
            p2025, _ = AssessmentSchemePolicy.objects.get_or_create(
                scheme=scheme_2025,
                version=1,
                defaults={
                    'name': 'VTU 2025 Scheme CIE Regulations (11-PO)',
                    'effective_from': date(2025, 8, 1),
                    'max_cie_marks': Decimal('50.00'),
                    'min_cie_passing_marks': Decimal('20.00'),
                    'test_aggregation_rule': TestAggregationRule.BEST_2_OF_3,
                    'max_test_component_marks': Decimal('30.00'),
                    'max_aat_component_marks': Decimal('20.00'),
                    'is_active': True,
                }
            )

        # Global Fallback CIE Policy
        p_global, _ = AssessmentSchemePolicy.objects.get_or_create(
            scheme=None,
            version=1,
            defaults={
                'name': 'VTU Institutional Default CIE Policy',
                'effective_from': date(2020, 1, 1),
                'max_cie_marks': Decimal('50.00'),
                'min_cie_passing_marks': Decimal('20.00'),
                'test_aggregation_rule': TestAggregationRule.BEST_2_OF_3,
                'max_test_component_marks': Decimal('30.00'),
                'max_aat_component_marks': Decimal('20.00'),
                'is_active': True,
            }
        )
        self.stdout.write(self.style.SUCCESS("  CIE Policies established."))

        # -------------------------------------------------------------
        # 2. Grading Policies
        # -------------------------------------------------------------
        self.stdout.write("  Creating versioned VTU 10-point Grading Policies...")
        if scheme_2022:
            GradingPolicy.objects.get_or_create(
                scheme=scheme_2022,
                version=1,
                defaults={
                    'name': 'VTU 2022 10-Point Absolute Grading Policy',
                    'effective_from': date(2022, 8, 1),
                    'min_see_passing_percentage': Decimal('35.00'),
                    'min_total_passing_percentage': Decimal('40.00'),
                    'is_active': True,
                }
            )

        if scheme_2025:
            GradingPolicy.objects.get_or_create(
                scheme=scheme_2025,
                version=1,
                defaults={
                    'name': 'VTU 2025 10-Point Absolute Grading Policy (11-PO)',
                    'effective_from': date(2025, 8, 1),
                    'min_see_passing_percentage': Decimal('35.00'),
                    'min_total_passing_percentage': Decimal('40.00'),
                    'is_active': True,
                }
            )

        gp_global, _ = GradingPolicy.objects.get_or_create(
            scheme=None,
            version=1,
            defaults={
                'name': 'VTU Standard 10-Point Grading Scale (Fallback)',
                'effective_from': date(2020, 1, 1),
                'min_see_passing_percentage': Decimal('35.00'),
                'min_total_passing_percentage': Decimal('40.00'),
                'is_active': True,
            }
        )
        self.stdout.write(self.style.SUCCESS("  Grading Policies established."))

        # -------------------------------------------------------------
        # 3. Assessment Components & Student CIE Marks
        # -------------------------------------------------------------
        target_offerings = CourseOffering.objects.filter(is_active=True).select_related('course__scheme')
        if not target_offerings.exists():
            self.stdout.write(self.style.WARNING("  No CourseOfferings found to attach assessments."))
            return

        for offering in target_offerings[:3]:
            course = offering.course
            self.stdout.write(f"  Setting up CIE components for {course.code} - {course.title}...")

            # 3 Internal Assessment Tests + 1 AAT Assignment
            comp_specs = [
                ("Internal Assessment Test 1 (IA-1)", ComponentType.INTERNAL_TEST, Decimal('50.00'), Decimal('30.00'), date(2024, 10, 15)),
                ("Internal Assessment Test 2 (IA-2)", ComponentType.INTERNAL_TEST, Decimal('50.00'), Decimal('30.00'), date(2024, 11, 20)),
                ("Internal Assessment Test 3 (IA-3)", ComponentType.INTERNAL_TEST, Decimal('50.00'), Decimal('30.00'), date(2024, 12, 18)),
                ("Alternate Assessment Tool (AAT-1)", ComponentType.ASSIGNMENT_AAT, Decimal('20.00'), Decimal('20.00'), date(2024, 11, 30)),
            ]

            components = []
            for cname, ctype, max_m, wt, cdate in comp_specs:
                comp, _ = AssessmentComponent.objects.get_or_create(
                    course_offering=offering,
                    name=cname,
                    defaults={
                        'component_type': ctype,
                        'max_marks': max_m,
                        'weightage': wt,
                        'conducted_date': cdate,
                        'is_locked': False,
                    }
                )
                components.append(comp)

            # Record marks for enrolled students
            enrollments = StudentCourseEnrollment.objects.filter(course_offering=offering, is_active=True).select_related('student')
            for idx, enr in enumerate(enrollments):
                st = enr.student

                # Vary student performance realistically
                if idx == 0:
                    ia_marks = [Decimal('46.00'), Decimal('48.00'), Decimal('45.00')]
                    aat_mark = Decimal('19.00')
                elif idx == 1:
                    ia_marks = [Decimal('38.00'), Decimal('35.00'), Decimal('40.00')]
                    aat_mark = Decimal('16.00')
                elif idx == 2:
                    ia_marks = [Decimal('28.00'), Decimal('30.00'), Decimal('25.00')]
                    aat_mark = Decimal('14.00')
                elif idx == 3:
                    # Borderline student
                    ia_marks = [Decimal('18.00'), Decimal('22.00'), Decimal('20.00')]
                    aat_mark = Decimal('10.00')
                else:
                    # Detained in CIE student (< 20/50 total)
                    ia_marks = [Decimal('10.00'), Decimal('12.00'), Decimal('8.00')]
                    aat_mark = Decimal('5.00')

                for c_idx, comp in enumerate(components[:3]):
                    StudentAssessmentMark.objects.update_or_create(
                        assessment_component=comp,
                        student=st,
                        defaults={
                            'marks_obtained': ia_marks[c_idx],
                            'is_absent': False,
                            'remarks': 'Conducted per schedule',
                            'entered_by': admin_user
                        }
                    )
                # AAT
                StudentAssessmentMark.objects.update_or_create(
                    assessment_component=components[3],
                    student=st,
                    defaults={
                        'marks_obtained': aat_mark,
                        'is_absent': False,
                        'remarks': 'Technical assignment submitted',
                        'entered_by': admin_user
                    }
                )

            # -------------------------------------------------------------
            # 4. Consolidate CIE & Check Attendance / Passing Rules
            # -------------------------------------------------------------
            policy = AssessmentSchemePolicy.get_policy_for_scheme(course.scheme)
            att_policy = AttendancePolicy.get_policy_for_scheme(course.scheme)

            sessions = ClassSession.objects.filter(course_offering=offering, status=SessionStatus.CONDUCTED, attendance_taken=True)
            total_conducted_hours = sum(s.hours_conducted for s in sessions)

            for enr in enrollments:
                st = enr.student
                test_scores = []
                aat_scores = []

                for comp in components:
                    mark = StudentAssessmentMark.objects.filter(assessment_component=comp, student=st).first()
                    m_val = mark.marks_obtained if (mark and not mark.is_absent) else None
                    if comp.component_type == ComponentType.INTERNAL_TEST:
                        test_scores.append((m_val, comp.max_marks))
                    else:
                        aat_scores.append((m_val, comp.max_marks))

                tests_scaled, aat_scaled, total_cie, is_cie_passed = policy.calculate_cie_scores(test_scores, aat_scores)

                is_attendance_ok = True
                if total_conducted_hours > 0:
                    records = AttendanceRecord.objects.filter(session__in=sessions, student=st)
                    attended_h = sum(r.session.hours_conducted for r in records if r.status == AttendanceStatus.PRESENT)
                    att_pct = round((attended_h / total_conducted_hours) * 100, 2)
                    if Decimal(str(att_pct)) < att_policy.condonation_percentage_allowed:
                        is_attendance_ok = False

                is_eligible = is_cie_passed and is_attendance_ok

                CourseCIEConsolidation.objects.update_or_create(
                    course_offering=offering,
                    student=st,
                    defaults={
                        'policy': policy,
                        'tests_scaled_mark': tests_scaled,
                        'aat_scaled_mark': aat_scaled,
                        'total_cie_mark': total_cie,
                        'is_eligible_for_see': is_eligible,
                        'status': CIEStatus.APPROVED,
                        'submitted_by': admin_user,
                        'approved_by': admin_user,
                        'approved_at': timezone.now()
                    }
                )

        self.stdout.write(self.style.SUCCESS("  CIE marks calculated, consolidated, and approved."))

        # -------------------------------------------------------------
        # 5. Examination Session
        # -------------------------------------------------------------
        self.stdout.write("  Creating Examination Session...")
        exam_session, _ = ExaminationSession.objects.get_or_create(
            session_code='VTU-2024-ODD-REG',
            defaults={
                'academic_year': ay,
                'name': 'VTU Odd Semester Regular Examinations - Jan/Feb 2025',
                'exam_type': ExamType.REGULAR,
                'start_date': date(2025, 1, 10),
                'end_date': date(2025, 2, 15),
                'is_active': True,
                'is_results_published': False
            }
        )

        # -------------------------------------------------------------
        # 6. SEE Examination Results & Sample Moderation
        # -------------------------------------------------------------
        self.stdout.write("  Recording SEE Marks & Computing VTU Grades...")
        primary_offering = target_offerings.first()
        g_policy = GradingPolicy.get_policy_for_scheme(primary_offering.course.scheme)

        enrollments = StudentCourseEnrollment.objects.filter(course_offering=primary_offering, is_active=True).select_related('student')
        sample_moderated_result = None

        for idx, enr in enumerate(enrollments):
            st = enr.student
            cie_rec = CourseCIEConsolidation.objects.filter(course_offering=primary_offering, student=st).first()
            cie_mark = cie_rec.total_cie_mark if cie_rec else Decimal('0.00')

            # Synthesize SEE paper marks
            if idx == 0:
                raw_see = Decimal('88.00') # out of 100 -> 44.00
            elif idx == 1:
                raw_see = Decimal('72.00') # out of 100 -> 36.00
            elif idx == 2:
                raw_see = Decimal('56.00') # out of 100 -> 28.00
            elif idx == 3:
                # Borderline candidate for moderation demo: 44 raw -> 22.00 scaled + 20.00 cie = 42.00
                raw_see = Decimal('44.00')
            else:
                raw_see = Decimal('24.00') # out of 100 -> 12.00 (Fail)

            scaled_see = round(raw_see / Decimal('2.0'), 2)
            is_detained_cie = (cie_rec is not None and not cie_rec.is_eligible_for_see and cie_mark < Decimal('20.00'))

            letter_grade, grade_pt, res_status, credits_earned = g_policy.calculate_grade(
                cie_marks=cie_mark,
                see_marks=scaled_see,
                max_cie=primary_offering.course.total_cie_marks,
                max_see=primary_offering.course.total_see_marks,
                course_credits=primary_offering.course.credits,
                is_absent=False,
                is_detained_cie=is_detained_cie
            )

            res, _ = CourseExamResult.objects.update_or_create(
                examination=exam_session,
                course_offering=primary_offering,
                student=st,
                defaults={
                    'cie_consolidation': cie_rec,
                    'cie_marks': cie_mark,
                    'see_raw_marks': raw_see,
                    'see_scaled_marks': scaled_see,
                    'total_marks': cie_mark + scaled_see,
                    'letter_grade': letter_grade,
                    'grade_point': grade_pt,
                    'credits_earned': credits_earned,
                    'result_status': res_status,
                    'status': ResultPublicationState.APPROVED,
                    'version': 1,
                    'is_latest': True,
                    'entered_by': admin_user,
                    'approved_by': admin_user,
                    'approved_at': timezone.now()
                }
            )

            if idx == 3:
                sample_moderated_result = res

        # Demonstrate Moderation & Versioned Revision Log for student idx=3
        if sample_moderated_result:
            self.stdout.write("  Applying departmental moderation and recording revision log...")
            old_res = sample_moderated_result
            old_res.is_latest = False
            old_res.save()

            mod_adjustment = Decimal('2.00')
            new_see = old_res.see_scaled_marks + mod_adjustment
            new_total = old_res.cie_marks + new_see

            new_grade, new_gp, new_stat, new_cr = g_policy.calculate_grade(
                cie_marks=old_res.cie_marks,
                see_marks=new_see,
                max_cie=primary_offering.course.total_cie_marks,
                max_see=primary_offering.course.total_see_marks,
                course_credits=primary_offering.course.credits,
                is_absent=False
            )

            new_result = CourseExamResult.objects.create(
                examination=exam_session,
                course_offering=primary_offering,
                student=old_res.student,
                cie_consolidation=old_res.cie_consolidation,
                cie_marks=old_res.cie_marks,
                see_raw_marks=old_res.see_raw_marks,
                see_scaled_marks=old_res.see_scaled_marks,
                moderation_marks=mod_adjustment,
                total_marks=new_total,
                letter_grade=new_grade,
                grade_point=new_gp,
                credits_earned=new_cr,
                result_status=new_stat,
                status=ResultPublicationState.APPROVED,
                version=old_res.version + 1,
                is_latest=True,
                entered_by=old_res.entered_by,
                moderated_by=admin_user,
                moderation_remarks="Valuation board reconciliation grace per VTU Examination Ordinance Clause 16.3",
                approved_by=admin_user,
                approved_at=timezone.now()
            )

            ResultRevisionLog.objects.create(
                result=new_result,
                previous_version=old_res.version,
                new_version=new_result.version,
                old_total_marks=old_res.total_marks,
                new_total_marks=new_total,
                old_grade=old_res.letter_grade,
                new_grade=new_grade,
                reason="Departmental moderation committee recommendation",
                authorized_by=admin_user
            )

        # -------------------------------------------------------------
        # 7. Publish Results
        # -------------------------------------------------------------
        self.stdout.write("  Officially publishing exam results...")
        CourseExamResult.objects.filter(
            examination=exam_session,
            is_latest=True,
            status=ResultPublicationState.APPROVED
        ).update(
            status=ResultPublicationState.PUBLISHED,
            published_at=timezone.now()
        )
        exam_session.is_results_published = True
        exam_session.save()

        self.stdout.write(self.style.SUCCESS("Phase 5 Assessment & Examination seeding completed successfully!"))
