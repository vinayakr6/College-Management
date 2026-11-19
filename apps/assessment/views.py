from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from django.views.generic import ListView, DetailView, CreateView, UpdateView, DeleteView, TemplateView, View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy, reverse
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages
from apps.accounts.permissions import RoleRequiredMixin
from apps.accounts.models import Role, log_audit_event
from apps.institution.models import AcademicRegulationScheme
from apps.faculty.models import FacultyProfile, FacultyCourseAssignment
from apps.students.models import StudentProfile, StudentCourseEnrollment
from apps.academics.models import CourseOffering
from apps.attendance.models import ClassSession, AttendanceRecord, AttendancePolicy, AttendanceStatus, SessionStatus
from .models import (
    AssessmentSchemePolicy, AssessmentComponent, StudentAssessmentMark,
    CourseCIEConsolidation, ComponentType, CIEStatus, TestAggregationRule
)
from .forms import AssessmentSchemePolicyForm, AssessmentComponentForm


class AssessmentPolicyListView(RoleRequiredMixin, ListView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.IQAC_NBA, Role.HOD]
    model = AssessmentSchemePolicy
    template_name = 'assessment/policy_list.html'
    context_object_name = 'policies'


class AssessmentPolicyCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.IQAC_NBA]
    model = AssessmentSchemePolicy
    form_class = AssessmentSchemePolicyForm
    template_name = 'assessment/policy_form.html'
    success_url = reverse_lazy('assessment:policy_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='AssessmentSchemePolicy',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Created assessment CIE policy: {self.object.name} (Max: {self.object.max_cie_marks})"
        )
        messages.success(self.request, f"Assessment policy '{self.object.name}' created.")
        return response


class AssessmentPolicyUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.IQAC_NBA]
    model = AssessmentSchemePolicy
    form_class = AssessmentSchemePolicyForm
    template_name = 'assessment/policy_form.html'
    success_url = reverse_lazy('assessment:policy_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        log_audit_event(
            action='UPDATE',
            model_name='AssessmentSchemePolicy',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Updated assessment CIE policy: {self.object.name}"
        )
        messages.success(self.request, f"Assessment policy '{self.object.name}' updated.")
        return response


class FacultyCIEWorkspaceView(LoginRequiredMixin, TemplateView):
    """
    Main landing workspace for Continuous Internal Evaluation.
    Faculty manage components and marks for assigned courses; HODs/Admins can view all.
    """
    template_name = 'assessment/workspace.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        profile = getattr(user, 'profile', None)

        if profile and profile.role == Role.FACULTY and hasattr(user, 'faculty_profile'):
            faculty = user.faculty_profile
            offerings = CourseOffering.objects.filter(
                faculty_assignments__faculty=faculty,
                is_active=True
            ).select_related('course__scheme', 'academic_year', 'semester', 'section').distinct()
        else:
            offerings = CourseOffering.objects.filter(
                is_active=True
            ).select_related('course__scheme', 'academic_year', 'semester', 'section').distinct()

        # Build summary for each offering
        offering_summaries = []
        for o in offerings:
            components = o.assessment_components.all()
            cie_records = o.cie_records.all()
            total_enrolled = o.student_enrollments.filter(is_active=True).count()
            cie_status = cie_records.first().status if cie_records.exists() else 'NOT_CALCULATED'

            offering_summaries.append({
                'offering': o,
                'components_count': components.count(),
                'total_enrolled': total_enrolled,
                'cie_status': cie_status,
                'has_cie': cie_records.exists(),
            })

        ctx['offering_summaries'] = offering_summaries
        ctx['can_manage_policy'] = profile and profile.role in [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD]
        return ctx


class CourseComponentsListView(LoginRequiredMixin, TemplateView):
    """
    Lists all configured assessment components for a specific CourseOffering.
    """
    template_name = 'assessment/component_list.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        offering = get_object_or_404(CourseOffering, pk=self.kwargs['offering_id'])
        components = offering.assessment_components.all().order_by('conducted_date', 'id')
        cie_records = offering.cie_records.select_related('student__user').all()

        policy = AssessmentSchemePolicy.get_policy_for_scheme(offering.course.scheme)

        ctx.update({
            'offering': offering,
            'components': components,
            'cie_records': cie_records,
            'policy': policy,
            'can_edit': self.request.user.profile.role in [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.FACULTY],
        })
        return ctx


class AssessmentComponentCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.FACULTY]
    model = AssessmentComponent
    form_class = AssessmentComponentForm
    template_name = 'assessment/component_form.html'

    def get_initial(self):
        initial = super().get_initial()
        if 'offering_id' in self.kwargs:
            initial['course_offering'] = self.kwargs['offering_id']
        return initial

    def form_valid(self, form):
        response = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='AssessmentComponent',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Created assessment component: {self.object.name} for {self.object.course_offering.course.code}"
        )
        messages.success(self.request, f"Assessment component '{self.object.name}' created.")
        return response

    def get_success_url(self):
        return reverse('assessment:component_list', kwargs={'offering_id': self.object.course_offering.pk})


class AssessmentComponentUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.FACULTY]
    model = AssessmentComponent
    form_class = AssessmentComponentForm
    template_name = 'assessment/component_form.html'

    def form_valid(self, form):
        response = super().form_valid(form)
        log_audit_event(
            action='UPDATE',
            model_name='AssessmentComponent',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Updated assessment component: {self.object.name}"
        )
        messages.success(self.request, f"Assessment component '{self.object.name}' updated.")
        return response

    def get_success_url(self):
        return reverse('assessment:component_list', kwargs={'offering_id': self.object.course_offering.pk})


class AssessmentComponentDeleteView(RoleRequiredMixin, DeleteView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD]
    model = AssessmentComponent
    template_name = 'assessment/component_confirm_delete.html'

    def delete(self, request, *args, **kwargs):
        obj = self.get_object()
        offering_id = obj.course_offering.pk
        log_audit_event(
            action='DELETE',
            model_name='AssessmentComponent',
            object_id=str(obj.pk),
            object_repr=str(obj),
            user=request.user,
            details=f"Deleted assessment component: {obj.name} for {obj.course_offering.course.code}"
        )
        messages.success(request, f"Component '{obj.name}' deleted.")
        return super().delete(request, *args, **kwargs)

    def get_success_url(self):
        return reverse('assessment:component_list', kwargs={'offering_id': self.object.course_offering.pk})


class EnterMarksView(RoleRequiredMixin, View):
    """
    Batch marks entry sheet for an AssessmentComponent across enrolled students.
    """
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.FACULTY]
    template_name = 'assessment/enter_marks.html'

    def get(self, request, component_id, *args, **kwargs):
        component = get_object_or_404(AssessmentComponent, pk=component_id)
        offering = component.course_offering

        enrollments = StudentCourseEnrollment.objects.filter(
            course_offering=offering,
            is_active=True
        ).select_related('student__user', 'student__cohort').order_by('student__usn')

        # Existing marks map
        existing_marks = {
            m.student_id: m for m in component.student_marks.all()
        }

        student_rows = []
        for enr in enrollments:
            st = enr.student
            existing = existing_marks.get(st.id)
            student_rows.append({
                'student': st,
                'mark_record': existing,
                'marks_obtained': existing.marks_obtained if existing else '',
                'is_absent': existing.is_absent if existing else False,
                'remarks': existing.remarks if existing else '',
            })

        return render(request, self.template_name, {
            'component': component,
            'offering': offering,
            'student_rows': student_rows,
        })

    def post(self, request, component_id, *args, **kwargs):
        component = get_object_or_404(AssessmentComponent, pk=component_id)
        if component.is_locked:
            messages.error(request, "This assessment component is locked. Modification is not permitted.")
            return redirect('assessment:component_list', offering_id=component.course_offering.pk)

        offering = component.course_offering
        enrollments = StudentCourseEnrollment.objects.filter(
            course_offering=offering,
            is_active=True
        ).select_related('student')

        updated_count = 0
        with transaction.atomic():
            for enr in enrollments:
                st = enr.student
                marks_str = request.POST.get(f'marks_{st.id}', '').strip()
                is_absent = request.POST.get(f'absent_{st.id}') == 'on'
                remarks = request.POST.get(f'remarks_{st.id}', '').strip()

                marks_val = None
                if not is_absent and marks_str != '':
                    try:
                        marks_val = Decimal(marks_str)
                        if marks_val < Decimal('0.00') or marks_val > component.max_marks:
                            messages.error(request, f"Marks for USN {st.usn} ({marks_val}) must be between 0 and {component.max_marks}.")
                            return redirect('assessment:enter_marks', component_id=component.pk)
                    except Exception:
                        messages.error(request, f"Invalid marks value for USN {st.usn}: '{marks_str}'")
                        return redirect('assessment:enter_marks', component_id=component.pk)

                record, _ = StudentAssessmentMark.objects.update_or_create(
                    assessment_component=component,
                    student=st,
                    defaults={
                        'marks_obtained': Decimal('0.00') if is_absent else marks_val,
                        'is_absent': is_absent,
                        'remarks': remarks,
                        'entered_by': request.user,
                    }
                )
                updated_count += 1

            log_audit_event(
                action='UPDATE',
                model_name='StudentAssessmentMark',
                object_id=str(component.pk),
                object_repr=str(component),
                user=request.user,
                details=f"Entered/updated marks for {updated_count} students in {component.name} ({offering.course.code})"
            )

        messages.success(request, f"Successfully recorded marks for {updated_count} students in '{component.name}'.")
        return redirect('assessment:component_list', offering_id=offering.pk)


class CalculateCIEConsolidationView(RoleRequiredMixin, View):
    """
    Executes scheme calculation policy to aggregate tests and assignments into final CIE scores.
    Also verifies SEE eligibility against minimum CIE passing marks (20/50) and Phase 4 attendance compliance.
    """
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.FACULTY]

    def post(self, request, offering_id, *args, **kwargs):
        offering = get_object_or_404(CourseOffering, pk=offering_id)
        scheme = offering.course.scheme
        policy = AssessmentSchemePolicy.get_policy_for_scheme(scheme)

        components = offering.assessment_components.all()
        if not components.exists():
            messages.error(request, "Cannot calculate CIE: No assessment components configured for this course.")
            return redirect('assessment:component_list', offering_id=offering.pk)

        enrollments = StudentCourseEnrollment.objects.filter(
            course_offering=offering,
            is_active=True
        ).select_related('student')

        # Attendance Policy and sessions for SEE eligibility cross-check
        att_policy = AttendancePolicy.get_policy_for_scheme(scheme)
        conducted_sessions = ClassSession.objects.filter(
            course_offering=offering,
            status=SessionStatus.CONDUCTED,
            attendance_taken=True
        )
        total_conducted_hours = sum(s.hours_conducted for s in conducted_sessions)

        calculated_count = 0
        with transaction.atomic():
            for enr in enrollments:
                st = enr.student

                # 1. Gather test and AAT scores for this student
                test_scores = []
                aat_scores = []

                for comp in components:
                    mark = StudentAssessmentMark.objects.filter(
                        assessment_component=comp,
                        student=st
                    ).first()
                    m_val = mark.marks_obtained if (mark and not mark.is_absent) else None

                    if comp.component_type == ComponentType.INTERNAL_TEST:
                        test_scores.append((m_val, comp.max_marks))
                    else:
                        aat_scores.append((m_val, comp.max_marks))

                # 2. Run Policy Aggregation
                tests_scaled, aat_scaled, total_cie, is_cie_passed = policy.calculate_cie_scores(test_scores, aat_scores)

                # 3. Cross-Check Attendance Requirement (Phase 4 integration)
                is_attendance_ok = True
                if total_conducted_hours > 0:
                    records = AttendanceRecord.objects.filter(session__in=conducted_sessions, student=st)
                    attended_h = 0
                    for r in records:
                        if r.status == AttendanceStatus.PRESENT:
                            attended_h += r.session.hours_conducted
                        elif r.status == AttendanceStatus.ON_DUTY and att_policy.count_od_as_present:
                            attended_h += r.session.hours_conducted
                    att_pct = round((attended_h / total_conducted_hours) * 100, 2)
                    # Detained if below condonation threshold
                    if Decimal(str(att_pct)) < att_policy.condonation_percentage_allowed:
                        is_attendance_ok = False

                # Direct SEE eligibility requires passing CIE and satisfying attendance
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
                        'status': CIEStatus.DRAFT,
                        'submitted_by': request.user,
                    }
                )
                calculated_count += 1

            log_audit_event(
                action='CALCULATE',
                model_name='CourseCIEConsolidation',
                object_id=str(offering.pk),
                object_repr=str(offering),
                user=request.user,
                details=f"Calculated and consolidated CIE scores for {calculated_count} students in {offering.course.code}"
            )

        messages.success(request, f"Successfully computed and consolidated CIE for {calculated_count} students using policy '{policy.name}'.")
        return redirect('assessment:component_list', offering_id=offering.pk)


class SubmitCIEView(RoleRequiredMixin, View):
    """
    Faculty submits finalized CIE records to HOD for approval.
    """
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD, Role.FACULTY]

    def post(self, request, offering_id, *args, **kwargs):
        offering = get_object_or_404(CourseOffering, pk=offering_id)
        records = offering.cie_records.all()
        if not records.exists():
            messages.error(request, "No CIE records found. Please calculate CIE first.")
            return redirect('assessment:component_list', offering_id=offering.pk)

        records.update(status=CIEStatus.SUBMITTED, submitted_by=request.user)

        log_audit_event(
            action='SUBMIT',
            model_name='CourseCIEConsolidation',
            object_id=str(offering.pk),
            object_repr=str(offering),
            user=request.user,
            details=f"Submitted CIE marks to HOD for course {offering.course.code}"
        )
        messages.success(request, f"CIE marks for {offering.course.code} submitted to Head of Department for review.")
        return redirect('assessment:component_list', offering_id=offering.pk)


class ApproveCIEView(RoleRequiredMixin, View):
    """
    HOD / Principal approves submitted CIE records.
    """
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD]

    def post(self, request, offering_id, *args, **kwargs):
        offering = get_object_or_404(CourseOffering, pk=offering_id)
        records = offering.cie_records.all()
        if not records.exists():
            messages.error(request, "No CIE records found.")
            return redirect('assessment:component_list', offering_id=offering.pk)

        records.update(status=CIEStatus.APPROVED, approved_by=request.user, approved_at=timezone.now())

        log_audit_event(
            action='APPROVE',
            model_name='CourseCIEConsolidation',
            object_id=str(offering.pk),
            object_repr=str(offering),
            user=request.user,
            details=f"Approved CIE marks for course {offering.course.code}"
        )
        messages.success(request, f"CIE marks for {offering.course.code} approved.")
        return redirect('assessment:component_list', offering_id=offering.pk)


class StudentCIEView(LoginRequiredMixin, TemplateView):
    """
    Personal student view to inspect Continuous Internal Evaluation (CIE) scores across courses.
    """
    template_name = 'assessment/student_cie.html'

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

        course_cie_list = []
        if selected_student:
            enrollments = StudentCourseEnrollment.objects.filter(
                student=selected_student,
                is_active=True
            ).select_related('course_offering__course', 'course_offering__semester')

            for enr in enrollments:
                offering = enr.course_offering
                cie_record = CourseCIEConsolidation.objects.filter(
                    course_offering=offering,
                    student=selected_student
                ).select_related('policy').first()

                components = offering.assessment_components.all().order_by('conducted_date', 'id')
                comp_breakdown = []
                for comp in components:
                    mark = StudentAssessmentMark.objects.filter(assessment_component=comp, student=selected_student).first()
                    comp_breakdown.append({
                        'component': comp,
                        'mark': mark,
                    })

                course_cie_list.append({
                    'offering': offering,
                    'course': offering.course,
                    'cie_record': cie_record,
                    'components': comp_breakdown,
                })

        ctx.update({
            'selected_student': selected_student,
            'course_cie_list': course_cie_list,
        })
        if profile and profile.role != Role.STUDENT:
            ctx['students_list'] = StudentProfile.objects.select_related('user', 'program').all().order_by('usn')[:50]
        return ctx
