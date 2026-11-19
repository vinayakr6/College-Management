import csv
from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from django.views.generic import ListView, DetailView, CreateView, UpdateView, TemplateView, View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy, reverse
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages
from django.http import HttpResponse
from apps.accounts.permissions import RoleRequiredMixin
from apps.accounts.models import Role, log_audit_event
from apps.institution.models import Department, Semester, Section
from apps.students.models import StudentProfile, StudentCourseEnrollment
from apps.academics.models import CourseOffering
from apps.attendance.models import ClassSession, AttendanceRecord, AttendancePolicy, AttendanceStatus, SessionStatus
from apps.assessment.models import CourseCIEConsolidation, CIEStatus
from .models import (
    ExaminationSession, GradingPolicy, CourseExamResult,
    ResultRevisionLog, ResultPublicationState, ResultStatus
)
from .forms import ExaminationSessionForm, GradingPolicyForm


class ExaminationSessionListView(LoginRequiredMixin, ListView):
    model = ExaminationSession
    template_name = 'examinations/session_list.html'
    context_object_name = 'exam_sessions'


class ExaminationSessionCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.EXAM_CELL]
    model = ExaminationSession
    form_class = ExaminationSessionForm
    template_name = 'examinations/session_form.html'
    success_url = reverse_lazy('examinations:session_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='ExaminationSession',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Created examination session: {self.object.name} ({self.object.session_code})"
        )
        messages.success(self.request, f"Examination session '{self.object.name}' created.")
        return response


class ExaminationSessionUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.EXAM_CELL]
    model = ExaminationSession
    form_class = ExaminationSessionForm
    template_name = 'examinations/session_form.html'
    success_url = reverse_lazy('examinations:session_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        log_audit_event(
            action='UPDATE',
            model_name='ExaminationSession',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Updated examination session: {self.object.name}"
        )
        messages.success(self.request, f"Examination session '{self.object.name}' updated.")
        return response


class GradingPolicyListView(RoleRequiredMixin, ListView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.EXAM_CELL, Role.IQAC_NBA]
    model = GradingPolicy
    template_name = 'examinations/policy_list.html'
    context_object_name = 'grading_policies'


class GradingPolicyCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.EXAM_CELL, Role.IQAC_NBA]
    model = GradingPolicy
    form_class = GradingPolicyForm
    template_name = 'examinations/policy_form.html'
    success_url = reverse_lazy('examinations:policy_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='GradingPolicy',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Created grading policy: {self.object.name}"
        )
        messages.success(self.request, f"Grading policy '{self.object.name}' created.")
        return response


class GradingPolicyUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.EXAM_CELL, Role.IQAC_NBA]
    model = GradingPolicy
    form_class = GradingPolicyForm
    template_name = 'examinations/policy_form.html'
    success_url = reverse_lazy('examinations:policy_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        log_audit_event(
            action='UPDATE',
            model_name='GradingPolicy',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Updated grading policy: {self.object.name}"
        )
        messages.success(self.request, f"Grading policy '{self.object.name}' updated.")
        return response


class SEEEligibilityRosterView(RoleRequiredMixin, TemplateView):
    """
    Hall Ticket & SEE Examination Eligibility verification report.
    Cross-checks Phase 4 Attendance compliance and Phase 5 CIE passing thresholds.
    """
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.EXAM_CELL, Role.HOD]
    template_name = 'examinations/eligibility_roster.html'

    def get(self, request, *args, **kwargs):
        if request.GET.get('export') == 'csv':
            return self.export_csv(request)
        return super().get(request, *args, **kwargs)

    def get_roster_data(self, request):
        offering_id = request.GET.get('offering')
        dept_id = request.GET.get('department')

        offerings = CourseOffering.objects.filter(is_active=True).select_related(
            'course__scheme', 'course__department', 'semester', 'academic_year', 'section'
        )
        if offering_id:
            offerings = offerings.filter(pk=offering_id)
        elif dept_id:
            offerings = offerings.filter(course__department_id=dept_id)

        rows = []
        for offering in offerings:
            scheme = offering.course.scheme
            att_policy = AttendancePolicy.get_policy_for_scheme(scheme)

            sessions = ClassSession.objects.filter(
                course_offering=offering,
                status=SessionStatus.CONDUCTED,
                attendance_taken=True
            )
            total_conducted_hours = sum(s.hours_conducted for s in sessions)

            enrollments = StudentCourseEnrollment.objects.filter(
                course_offering=offering,
                is_active=True
            ).select_related('student__user', 'student__cohort')

            for enr in enrollments:
                st = enr.student

                # 1. Attendance Check
                att_pct = Decimal('100.00')
                is_att_detained = False
                if total_conducted_hours > 0:
                    records = AttendanceRecord.objects.filter(session__in=sessions, student=st)
                    attended_h = 0
                    for r in records:
                        if r.status == AttendanceStatus.PRESENT:
                            attended_h += r.session.hours_conducted
                        elif r.status == AttendanceStatus.ON_DUTY and att_policy.count_od_as_present:
                            attended_h += r.session.hours_conducted
                    att_pct = Decimal(str(round((attended_h / total_conducted_hours) * 100, 2)))
                    if att_pct < att_policy.condonation_percentage_allowed:
                        is_att_detained = True

                # 2. CIE Check
                cie_record = CourseCIEConsolidation.objects.filter(course_offering=offering, student=st).first()
                cie_marks = cie_record.total_cie_mark if cie_record else Decimal('0.00')
                cie_status = cie_record.status if cie_record else 'NOT_ENTERED'
                is_cie_passed = cie_marks >= Decimal('20.00')

                # Overall Hall Ticket Eligibility Status
                if is_att_detained:
                    status_code = 'DETAINED_ATTENDANCE'
                    status_label = f'Detained (Attendance: {att_pct}%)'
                    badge = 'badge-danger'
                    eligible = False
                elif not is_cie_passed:
                    status_code = 'DETAINED_CIE'
                    status_label = f'Ineligible (CIE: {cie_marks}/50 < 20)'
                    badge = 'badge-warning'
                    eligible = False
                else:
                    status_code = 'ELIGIBLE'
                    status_label = 'Eligible for Hall Ticket'
                    badge = 'badge-success'
                    eligible = True

                rows.append({
                    'usn': st.usn,
                    'name': st.full_name,
                    'course_code': offering.course.code,
                    'course_title': offering.course.title,
                    'section': offering.section.name if offering.section else 'All',
                    'attendance_pct': att_pct,
                    'cie_marks': cie_marks,
                    'cie_status': cie_status,
                    'is_eligible': eligible,
                    'status_code': status_code,
                    'status_label': status_label,
                    'badge': badge,
                })
        return rows

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['departments'] = Department.objects.all().order_by('name')
        ctx['offerings'] = CourseOffering.objects.filter(is_active=True).select_related('course', 'section')
        ctx['selected_dept'] = self.request.GET.get('department')
        ctx['selected_offering'] = self.request.GET.get('offering')
        roster_rows = self.get_roster_data(self.request)
        ctx['roster_rows'] = roster_rows
        ctx['eligible_count'] = sum(1 for r in roster_rows if r['is_eligible'])
        ctx['detained_count'] = sum(1 for r in roster_rows if not r['is_eligible'])
        return ctx

    def export_csv(self, request):
        rows = self.get_roster_data(request)
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="see_eligibility_roster.csv"'
        writer = csv.writer(response)
        writer.writerow([
            'USN', 'Student Name', 'Course Code', 'Course Title',
            'Section', 'Attendance %', 'CIE Marks (out of 50)', 'SEE Eligibility Status'
        ])
        for r in rows:
            writer.writerow([
                r['usn'], r['name'], r['course_code'], r['course_title'],
                r['section'], f"{r['attendance_pct']}%", r['cie_marks'], r['status_label']
            ])
        return response


class EnterSEEMarksView(RoleRequiredMixin, View):
    """
    Marks entry interface for Semester End Examination (SEE) scores.
    Automatically fetches frozen CIE marks, applies GradingPolicy, and computes provisional letter grades.
    """
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.EXAM_CELL, Role.HOD, Role.FACULTY]
    template_name = 'examinations/enter_see_marks.html'

    def get(self, request, session_id, offering_id, *args, **kwargs):
        exam_session = get_object_or_404(ExaminationSession, pk=session_id)
        offering = get_object_or_404(CourseOffering, pk=offering_id)
        scheme = offering.course.scheme
        grading_policy = GradingPolicy.get_policy_for_scheme(scheme)

        enrollments = StudentCourseEnrollment.objects.filter(
            course_offering=offering,
            is_active=True
        ).select_related('student__user', 'student__cohort').order_by('student__usn')

        # Existing exam results map
        existing_results = {
            r.student_id: r for r in CourseExamResult.objects.filter(
                examination=exam_session,
                course_offering=offering,
                is_latest=True
            )
        }

        # CIE consolidations map
        cie_map = {
            c.student_id: c for c in CourseCIEConsolidation.objects.filter(course_offering=offering)
        }

        student_rows = []
        for enr in enrollments:
            st = enr.student
            res = existing_results.get(st.id)
            cie = cie_map.get(st.id)

            cie_marks = cie.total_cie_mark if cie else Decimal('0.00')

            student_rows.append({
                'student': st,
                'cie_marks': cie_marks,
                'result_record': res,
                'see_raw_marks': res.see_raw_marks if res else '',
                'see_scaled_marks': res.see_scaled_marks if res else '',
                'total_marks': res.total_marks if res else '',
                'letter_grade': res.letter_grade if res else '',
                'result_status': res.result_status if res else '',
                'status': res.status if res else 'DRAFT',
            })

        return render(request, self.template_name, {
            'exam_session': exam_session,
            'offering': offering,
            'grading_policy': grading_policy,
            'student_rows': student_rows,
        })

    def post(self, request, session_id, offering_id, *args, **kwargs):
        exam_session = get_object_or_404(ExaminationSession, pk=session_id)
        offering = get_object_or_404(CourseOffering, pk=offering_id)
        scheme = offering.course.scheme
        grading_policy = GradingPolicy.get_policy_for_scheme(scheme)

        enrollments = StudentCourseEnrollment.objects.filter(
            course_offering=offering,
            is_active=True
        ).select_related('student')

        cie_map = {
            c.student_id: c for c in CourseCIEConsolidation.objects.filter(course_offering=offering)
        }

        processed_count = 0
        with transaction.atomic():
            for enr in enrollments:
                st = enr.student
                raw_str = request.POST.get(f'see_raw_{st.id}', '').strip()
                is_absent = request.POST.get(f'absent_{st.id}') == 'on'

                cie_record = cie_map.get(st.id)
                cie_marks = cie_record.total_cie_mark if cie_record else Decimal('0.00')

                see_raw = None
                see_scaled = None
                if not is_absent and raw_str != '':
                    try:
                        see_raw = Decimal(raw_str)
                        # Scaling: if raw paper is out of 100, scale to 50
                        if offering.course.total_see_marks == 50 and see_raw > Decimal('50.00'):
                            see_scaled = round(see_raw / Decimal('2.0'), 2)
                        else:
                            see_scaled = see_raw
                    except Exception:
                        messages.error(request, f"Invalid SEE marks for {st.usn}: '{raw_str}'")
                        return redirect('examinations:enter_see_marks', session_id=session_id, offering_id=offering_id)

                # Determine detention flags
                is_detained_cie = (cie_record is not None and not cie_record.is_eligible_for_see and cie_marks < Decimal('20.00'))

                # Calculate grade
                letter_grade, grade_pt, res_status, credits_earned = grading_policy.calculate_grade(
                    cie_marks=cie_marks,
                    see_marks=see_scaled,
                    max_cie=offering.course.total_cie_marks,
                    max_see=offering.course.total_see_marks,
                    course_credits=offering.course.credits,
                    is_absent=is_absent,
                    is_detained_cie=is_detained_cie
                )

                total_m = (cie_marks + (see_scaled or Decimal('0.00'))) if not is_absent else cie_marks

                # Check if existing latest version exists
                existing = CourseExamResult.objects.filter(
                    examination=exam_session,
                    course_offering=offering,
                    student=st,
                    is_latest=True
                ).first()

                if existing:
                    # Update draft
                    if existing.status in [ResultPublicationState.DRAFT, ResultPublicationState.SUBMITTED]:
                        existing.cie_marks = cie_marks
                        existing.see_raw_marks = see_raw
                        existing.see_scaled_marks = see_scaled
                        existing.total_marks = total_m
                        existing.letter_grade = letter_grade
                        existing.grade_point = grade_pt
                        existing.credits_earned = credits_earned
                        existing.result_status = res_status
                        existing.status = ResultPublicationState.SUBMITTED
                        existing.entered_by = request.user
                        existing.save()
                else:
                    CourseExamResult.objects.create(
                        examination=exam_session,
                        course_offering=offering,
                        student=st,
                        cie_consolidation=cie_record,
                        cie_marks=cie_marks,
                        see_raw_marks=see_raw,
                        see_scaled_marks=see_scaled,
                        total_marks=total_m,
                        letter_grade=letter_grade,
                        grade_point=grade_pt,
                        credits_earned=credits_earned,
                        result_status=res_status,
                        status=ResultPublicationState.SUBMITTED,
                        version=1,
                        is_latest=True,
                        entered_by=request.user
                    )
                processed_count += 1

            log_audit_event(
                action='UPDATE',
                model_name='CourseExamResult',
                object_id=f"{exam_session.pk}-{offering.pk}",
                object_repr=f"{exam_session.name} - {offering.course.code}",
                user=request.user,
                details=f"Entered SEE marks and calculated grades for {processed_count} students in {offering.course.code}"
            )

        messages.success(request, f"SEE marks registered and provisional grades calculated for {processed_count} students.")
        return redirect('examinations:marks_ledger')


class ModerationReviewView(RoleRequiredMixin, View):
    """
    Departmental examination committee review and moderation interface.
    Applies moderation/grace adjustments, preserves historical revision logs, and advances approval states.
    """
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.EXAM_CELL, Role.HOD]
    template_name = 'examinations/moderation_form.html'

    def get(self, request, result_id, *args, **kwargs):
        result = get_object_or_404(CourseExamResult, pk=result_id)
        return render(request, self.template_name, {
            'result': result,
            'revision_logs': result.revision_logs.all(),
        })

    def post(self, request, result_id, *args, **kwargs):
        result = get_object_or_404(CourseExamResult, pk=result_id)
        mod_str = request.POST.get('moderation_marks', '0.00').strip()
        mod_remarks = request.POST.get('moderation_remarks', '').strip()
        new_status = request.POST.get('status', ResultPublicationState.APPROVED)

        try:
            mod_val = Decimal(mod_str)
        except Exception:
            messages.error(request, f"Invalid moderation marks: '{mod_str}'")
            return redirect('examinations:moderation_review', result_id=result.pk)

        scheme = result.course_offering.course.scheme
        grading_policy = GradingPolicy.get_policy_for_scheme(scheme)

        with transaction.atomic():
            old_total = result.total_marks
            old_grade = result.letter_grade
            old_ver = result.version

            # Recalculate with moderation
            see_adjusted = (result.see_scaled_marks or Decimal('0.00')) + mod_val
            new_total = result.cie_marks + see_adjusted

            letter_grade, grade_pt, res_status, credits_earned = grading_policy.calculate_grade(
                cie_marks=result.cie_marks,
                see_marks=see_adjusted,
                max_cie=result.course_offering.course.total_cie_marks,
                max_see=result.course_offering.course.total_see_marks,
                course_credits=result.course_offering.course.credits,
                is_absent=(result.result_status == ResultStatus.ABSENT)
            )

            # If modifying an already approved or published result, archive previous version!
            if result.status in [ResultPublicationState.APPROVED, ResultPublicationState.PUBLISHED]:
                result.is_latest = False
                result.save()

                new_result = CourseExamResult.objects.create(
                    examination=result.examination,
                    course_offering=result.course_offering,
                    student=result.student,
                    cie_consolidation=result.cie_consolidation,
                    cie_marks=result.cie_marks,
                    see_raw_marks=result.see_raw_marks,
                    see_scaled_marks=result.see_scaled_marks,
                    moderation_marks=mod_val,
                    total_marks=new_total,
                    letter_grade=letter_grade,
                    grade_point=grade_pt,
                    credits_earned=credits_earned,
                    result_status=res_status,
                    status=new_status,
                    version=old_ver + 1,
                    is_latest=True,
                    entered_by=result.entered_by,
                    moderated_by=request.user,
                    moderation_remarks=mod_remarks,
                    approved_by=request.user if new_status == ResultPublicationState.APPROVED else None,
                    approved_at=timezone.now() if new_status == ResultPublicationState.APPROVED else None
                )

                ResultRevisionLog.objects.create(
                    result=new_result,
                    previous_version=old_ver,
                    new_version=new_result.version,
                    old_total_marks=old_total,
                    new_total_marks=new_total,
                    old_grade=old_grade,
                    new_grade=letter_grade,
                    reason=mod_remarks or "Official Moderation Adjustment",
                    authorized_by=request.user
                )

                target_res = new_result
            else:
                # Direct update for draft/submitted
                result.moderation_marks = mod_val
                result.moderation_remarks = mod_remarks
                result.total_marks = new_total
                result.letter_grade = letter_grade
                result.grade_point = grade_pt
                result.credits_earned = credits_earned
                result.result_status = res_status
                result.status = new_status
                result.moderated_by = request.user
                if new_status == ResultPublicationState.APPROVED:
                    result.approved_by = request.user
                    result.approved_at = timezone.now()
                result.save()
                target_res = result

            log_audit_event(
                action='MODERATE',
                model_name='CourseExamResult',
                object_id=str(target_res.pk),
                object_repr=str(target_res),
                user=request.user,
                details=f"Moderated result for {target_res.student.usn}: Total {old_total} -> {new_total}, Grade {old_grade} -> {letter_grade}"
            )

        messages.success(request, f"Moderation applied for {target_res.student.usn}. New Grade: {letter_grade} ({target_res.get_status_display()}).")
        return redirect('examinations:marks_ledger')


class PublishResultsView(RoleRequiredMixin, View):
    """
    Changes approved results to PUBLISHED state, unlocking visibility in student grade cards.
    """
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.EXAM_CELL]

    def post(self, request, session_id, *args, **kwargs):
        exam_session = get_object_or_404(ExaminationSession, pk=session_id)
        results = CourseExamResult.objects.filter(
            examination=exam_session,
            is_latest=True,
            status=ResultPublicationState.APPROVED
        )

        pub_count = results.count()
        if pub_count == 0:
            messages.warning(request, "No approved results ready for publication. Please approve results before publishing.")
            return redirect('examinations:marks_ledger')

        with transaction.atomic():
            results.update(
                status=ResultPublicationState.PUBLISHED,
                published_at=timezone.now()
            )
            exam_session.is_results_published = True
            exam_session.save()

            log_audit_event(
                action='PUBLISH',
                model_name='ExaminationSession',
                object_id=str(exam_session.pk),
                object_repr=str(exam_session),
                user=request.user,
                details=f"Published {pub_count} examination results for {exam_session.name}"
            )

        messages.success(request, f"Successfully published {pub_count} course examination results to students.")
        return redirect('examinations:marks_ledger')


class StudentGradeCardView(LoginRequiredMixin, TemplateView):
    """
    Student view for official semester grade card and transcript.
    Only displays results that have achieved PUBLISHED status.
    Calculates Semester Grade Point Average (SGPA).
    """
    template_name = 'examinations/student_grade_card.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        profile = getattr(user, 'profile', None)

        student_id = self.request.GET.get('student_id')
        selected_student = None

        if profile and profile.role == Role.STUDENT and hasattr(user, 'student_profile'):
            selected_student = user.student_profile
        elif student_id:
            selected_student = get_object_or_404(StudentProfile, pk=student_id)
        else:
            selected_student = StudentProfile.objects.select_related('user', 'program', 'cohort__regulation_scheme').first()

        results = []
        total_credits_registered = 0
        total_credits_earned = 0
        total_grade_points = 0
        sgpa = 0.00

        if selected_student:
            results_qs = CourseExamResult.objects.filter(
                student=selected_student,
                is_latest=True,
                status__in=[ResultPublicationState.PUBLISHED, ResultPublicationState.LOCKED]
            ).select_related('course_offering__course', 'course_offering__semester', 'examination')

            for r in results_qs:
                course = r.course_offering.course
                total_credits_registered += course.credits
                if r.result_status == ResultStatus.PASS:
                    total_credits_earned += r.credits_earned
                    total_grade_points += (r.credits_earned * (r.grade_point or 0))

                results.append(r)

            if total_credits_registered > 0 and total_credits_earned > 0:
                sgpa = round(total_grade_points / total_credits_registered, 2)

        ctx.update({
            'selected_student': selected_student,
            'results': results,
            'total_credits_registered': total_credits_registered,
            'total_credits_earned': total_credits_earned,
            'sgpa': sgpa,
        })
        if profile and profile.role != Role.STUDENT:
            ctx['students_list'] = StudentProfile.objects.select_related('user', 'program').all().order_by('usn')[:50]
        return ctx


class MarksLedgerReportView(RoleRequiredMixin, TemplateView):
    """
    Institutional / Departmental Examination Ledger and Result Gazette.
    Allows filtering by Exam Session, Department, Semester, and Course, with CSV export.
    """
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.EXAM_CELL, Role.HOD, Role.AUDITOR]
    template_name = 'examinations/marks_ledger.html'

    def get(self, request, *args, **kwargs):
        if request.GET.get('export') == 'csv':
            return self.export_csv(request)
        return super().get(request, *args, **kwargs)

    def get_ledger_data(self, request):
        session_id = request.GET.get('session')
        dept_id = request.GET.get('department')
        sem_id = request.GET.get('semester')
        offering_id = request.GET.get('offering')

        qs = CourseExamResult.objects.filter(is_latest=True).select_related(
            'examination', 'student__user', 'course_offering__course',
            'course_offering__semester', 'course_offering__section'
        )

        if session_id:
            qs = qs.filter(examination_id=session_id)
        if dept_id:
            qs = qs.filter(course_offering__course__department_id=dept_id)
        if sem_id:
            qs = qs.filter(course_offering__semester_id=sem_id)
        if offering_id:
            qs = qs.filter(course_offering_id=offering_id)

        return qs.order_by('course_offering__course__code', 'student__usn')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['sessions'] = ExaminationSession.objects.all().order_by('-start_date')
        ctx['departments'] = Department.objects.all().order_by('name')
        ctx['semesters'] = Semester.objects.all().order_by('number')
        ctx['offerings'] = CourseOffering.objects.filter(is_active=True).select_related('course', 'section')

        ctx['selected_session'] = self.request.GET.get('session')
        ctx['selected_dept'] = self.request.GET.get('department')
        ctx['selected_sem'] = self.request.GET.get('semester')
        ctx['selected_offering'] = self.request.GET.get('offering')

        results = self.get_ledger_data(self.request)
        ctx['results'] = results
        ctx['total_results'] = results.count()
        ctx['passed_count'] = sum(1 for r in results if r.result_status == ResultStatus.PASS)
        ctx['failed_count'] = sum(1 for r in results if r.result_status == ResultStatus.FAIL)
        ctx['pending_approval_count'] = sum(1 for r in results if r.status in [ResultPublicationState.SUBMITTED, ResultPublicationState.MODERATED])
        return ctx

    def export_csv(self, request):
        results = self.get_ledger_data(request)
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="examination_marks_ledger.csv"'
        writer = csv.writer(response)
        writer.writerow([
            'Exam Session', 'USN', 'Student Name', 'Course Code', 'Course Title',
            'CIE Marks (50)', 'SEE Scaled (50)', 'Moderation', 'Total (100)',
            'Letter Grade', 'Grade Point', 'Result Status', 'Publication State'
        ])
        for r in results:
            writer.writerow([
                r.examination.session_code,
                r.student.usn,
                r.student.full_name,
                r.course_offering.course.code,
                r.course_offering.course.title,
                r.cie_marks,
                r.see_scaled_marks if r.see_scaled_marks is not None else 'AB',
                r.moderation_marks,
                r.total_marks if r.total_marks is not None else '-',
                r.letter_grade or '-',
                r.grade_point if r.grade_point is not None else '-',
                r.get_result_status_display(),
                r.get_status_display()
            ])
        return response
