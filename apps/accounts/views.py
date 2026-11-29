"""
Views for authentication, role-based landing dashboard, audit trail inspection,
and institutional user administration.
"""

from django.conf import settings
from django.contrib.auth.views import LoginView, LogoutView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect
from django.utils import timezone
from django.views.generic import TemplateView, ListView, CreateView, UpdateView
from django.urls import reverse_lazy
from django.contrib import messages
from django.db.models import Avg, Count, Q
from django.contrib.auth.models import User
from .models import Role, AuditEvent, UserProfile
from .permissions import RoleRequiredMixin
from .forms import UserCreateForm, UserUpdateForm
from apps.institution.models import AcademicYear, Department, AcademicRegulationScheme, Cohort, Program
from apps.academics.models import Course, CourseOffering
from apps.faculty.models import FacultyProfile, FacultyCourseAssignment
from apps.students.models import StudentProfile, StudentCourseEnrollment
from apps.timetable.models import TimetableEntry, AcademicCalendarEvent
from apps.attendance.models import ClassSession, AttendanceRecord, AttendanceStatus
from apps.assessment.models import CIEStatus, CourseCIEConsolidation
from apps.examinations.models import ExaminationSession, CourseExamResult, ResultPublicationState, ResultStatus
from apps.obe.models import AttainmentRunStatus, CourseAttainmentRun, NBAEvidenceRecord, CourseOutcome
from apps.historical_import.models import ImportBatch
from apps.nba.models import NBACycle, SARDraftSnapshot, EvidenceReadinessItem, ReadinessStatus
from apps.iqac.models import AcademicEvent, ActionItemStatus, Committee, MeetingActionItem
from apps.research.models import ResearchPublication, StudentProject
from apps.placements.models import ApplicationStatus, PlacementApplication, PlacementDrive
from apps.library.models import Laboratory, LibraryResource
from apps.notifications.models import Notice, NoticeStatus, RequestStatus, ServiceRequest


DEV_QUICK_LOGIN_ACCOUNTS = [
    {'label': 'Super Admin', 'username': 'admin', 'password': 'CollegeAdmin@2026'},
    {'label': 'Principal', 'username': 'principal', 'password': 'CollegeAdmin@2026'},
    {'label': 'HOD CSE', 'username': 'hod_cse', 'password': 'CollegeAdmin@2026'},
    {'label': 'Faculty', 'username': 'faculty_vr', 'password': 'CollegeAdmin@2026'},
    {'label': 'Exam Cell', 'username': 'exam_cell', 'password': 'CollegeAdmin@2026'},
    {'label': 'IQAC', 'username': 'iqac_coord', 'password': 'CollegeAdmin@2026'},
    {'label': 'Student', 'username': 'student_demo', 'password': 'CollegeAdmin@2026'},
    {'label': 'Auditor', 'username': 'auditor', 'password': 'CollegeAdmin@2026'},
]


class UserLoginView(LoginView):
    template_name = 'registration/login.html'
    redirect_authenticated_user = True

    def get_success_url(self):
        return reverse_lazy('accounts:dashboard')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        show_dev = bool(settings.DEBUG and getattr(settings, 'ENABLE_DEV_QUICK_LOGIN', False))
        context['show_dev_quick_login'] = show_dev
        if show_dev:
            context['dev_quick_login_accounts'] = DEV_QUICK_LOGIN_ACCOUNTS
        return context

    def form_invalid(self, form):
        messages.error(self.request, "Invalid username or password. Please verify credentials.")
        return super().form_invalid(form)


class UserLogoutView(LogoutView):
    next_page = reverse_lazy('accounts:login')

    def dispatch(self, request, *args, **kwargs):
        messages.info(request, "You have been logged out securely.")
        return super().dispatch(request, *args, **kwargs)


class DashboardView(LoginRequiredMixin, TemplateView):
    """
    Main landing dashboard, dynamically tailored to the authenticated user's role.
    """
    template_name = 'accounts/dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        profile, _ = UserProfile.objects.get_or_create(user=user)

        context['profile'] = profile
        context['role'] = profile.role
        context['role_display'] = profile.get_role_display()

        # Institutional Counts
        context['dept_count'] = Department.objects.filter(is_active=True).count()
        context['prog_count'] = Program.objects.filter(is_active=True).count()
        context['scheme_count'] = AcademicRegulationScheme.objects.count()
        context['cohort_count'] = Cohort.objects.filter(is_active=True).count()
        context['course_count'] = Course.objects.filter(is_active=True).count()
        context['faculty_count'] = FacultyProfile.objects.filter(is_active=True).count()
        context['student_count'] = StudentProfile.objects.filter(enrollment_status='ACTIVE').count()
        context['timetable_entry_count'] = TimetableEntry.objects.filter(is_active=True).count()
        context['calendar_event_count'] = AcademicCalendarEvent.objects.count()
        context['session_count'] = ClassSession.objects.count()
        context['cie_records_count'] = CourseCIEConsolidation.objects.count()
        context['exam_session_count'] = ExaminationSession.objects.count()
        context['published_result_count'] = CourseExamResult.objects.filter(is_latest=True, status=ResultPublicationState.PUBLISHED).count()
        context['attainment_runs_count'] = CourseAttainmentRun.objects.filter(is_latest=True).count()
        context['nba_evidence_count'] = NBAEvidenceRecord.objects.count()
        context['course_outcomes_count'] = CourseOutcome.objects.count()
        context['migration_batches_count'] = ImportBatch.objects.count()
        context['nba_cycles_count'] = NBACycle.objects.count()
        context['sar_snapshots_count'] = SARDraftSnapshot.objects.count()
        context['iqac_committees_count'] = Committee.objects.filter(is_active=True).count()
        context['iqac_events_count'] = AcademicEvent.objects.count()
        context['research_pubs_count'] = ResearchPublication.objects.count()
        context['research_projects_count'] = StudentProject.objects.count()
        context['placements_drives_count'] = PlacementDrive.objects.count()
        context['placements_offers_count'] = PlacementApplication.objects.filter(
            status__in=[ApplicationStatus.OFFERED, ApplicationStatus.ACCEPTED]
        ).count()
        context['library_titles_count'] = LibraryResource.objects.filter(is_active=True).count()
        context['labs_count'] = Laboratory.objects.filter(is_active=True).count()
        context['published_notices_count'] = Notice.objects.filter(status=NoticeStatus.PUBLISHED).count()
        context['pending_requests_count'] = ServiceRequest.objects.filter(
            status__in=[RequestStatus.SUBMITTED, RequestStatus.UNDER_REVIEW, RequestStatus.HOD_ENDORSED]
        ).count()
        context['total_users'] = UserProfile.objects.count()

        # Audit and system summary for administrators and auditors
        if profile.role in [Role.SUPER_ADMIN, Role.AUDITOR] or user.is_superuser:
            context['recent_audits'] = AuditEvent.objects.all()[:8]
            context['total_audits'] = AuditEvent.objects.count()
        else:
            context['recent_audits'] = AuditEvent.objects.filter(user=user)[:5]

        # Information on current academic framework capabilities
        context['frameworks_supported'] = [
            {'name': 'VTU Pre-2025 Schemes', 'po_count': 12, 'status': 'Coexisting Active'},
            {'name': 'VTU 2025 Scheme Onwards', 'po_count': 11, 'status': 'Coexisting Active'},
        ]

        # Recent schemes
        context['recent_schemes'] = AcademicRegulationScheme.objects.all()[:4]

        # ------------------------------------------------------------------
        # Role-Tailored Reference Dashboard Data (Charts, Tables & Actions)
        # ------------------------------------------------------------------
        role_code = profile.role
        if user.is_superuser:
            role_code = Role.SUPER_ADMIN
        context['dash_role_code'] = role_code
        context['current_academic_year'] = AcademicYear.objects.filter(is_current=True).first()

        # Institutional baseline stats (only used by staff/management/overview panels)
        att_total = AttendanceRecord.objects.count()
        att_present = AttendanceRecord.objects.filter(
            status__in=[AttendanceStatus.PRESENT, AttendanceStatus.ON_DUTY]
        ).count()
        inst_att_pct = round((att_present / att_total) * 100) if att_total else 0

        res_total = CourseExamResult.objects.filter(is_latest=True).count()
        res_pass = CourseExamResult.objects.filter(is_latest=True, result_status=ResultStatus.PASS).count()
        inst_pass_pct = round((res_pass / res_total) * 100) if res_total else 0

        app_total = PlacementApplication.objects.count()
        app_placed = PlacementApplication.objects.filter(
            status__in=[ApplicationStatus.OFFERED, ApplicationStatus.ACCEPTED]
        ).count()
        inst_placement_pct = round((app_placed / app_total) * 100) if app_total else 0

        nba_items_total = EvidenceReadinessItem.objects.count()
        nba_items_verified = EvidenceReadinessItem.objects.filter(status=ReadinessStatus.VERIFIED).count()
        nba_items_progress = EvidenceReadinessItem.objects.filter(status=ReadinessStatus.IN_PROGRESS).count()
        nba_items_missing = EvidenceReadinessItem.objects.filter(status=ReadinessStatus.MISSING).count()
        nba_readiness_pct = round((nba_items_verified / nba_items_total) * 100) if nba_items_total else 0

        runs_count = context['attainment_runs_count']
        obe_pct = min(100, round((runs_count / max(1, CourseOffering.objects.filter(is_active=True).count())) * 100)) if runs_count else 0
        enroll_pct = min(100, round((context['student_count'] / max(1, context['cohort_count'] * 60)) * 100)) if context['student_count'] else 0

        context['inst_att_pct'] = inst_att_pct
        context['inst_pass_pct'] = inst_pass_pct
        context['inst_placement_pct'] = inst_placement_pct
        context['nba_readiness_pct'] = nba_readiness_pct
        context['nba_items_total'] = nba_items_total
        context['nba_items_verified'] = nba_items_verified
        context['nba_items_progress'] = nba_items_progress
        context['nba_items_missing'] = nba_items_missing
        context['pending_sar_count'] = SARDraftSnapshot.objects.filter(is_locked=False).count()
        context['pending_exam_drafts_count'] = ExaminationSession.objects.filter(is_results_published=False).count()

        # 1. SUPER ADMIN: User Distribution Donut + Academic Structure + Dept Breakdown
        if role_code == Role.SUPER_ADMIN:
            total_profiles = UserProfile.objects.count()
            stu_users = UserProfile.objects.filter(role=Role.STUDENT).count()
            fac_users = UserProfile.objects.filter(role__in=[Role.FACULTY, Role.HOD]).count()
            adm_users = max(0, total_profiles - stu_users - fac_users)
            denom = total_profiles or 1
            circ = 339.292
            stu_len = round((stu_users / denom) * circ, 2) if total_profiles else 0.0
            fac_len = round((fac_users / denom) * circ, 2) if total_profiles else 0.0
            adm_len = round(max(0.0, circ - stu_len - fac_len), 2) if total_profiles else 0.0
            context['user_dist'] = {
                'total': total_profiles,
                'students': stu_users,
                'students_pct': round((stu_users / denom) * 100, 1) if total_profiles else 0.0,
                'faculty': fac_users,
                'faculty_pct': round((fac_users / denom) * 100, 1) if total_profiles else 0.0,
                'admin': adm_users,
                'admin_pct': round((adm_users / denom) * 100, 1) if total_profiles else 0.0,
                'circ': circ,
                'stu_dash': f"{stu_len} {round(circ - stu_len, 2)}",
                'fac_dash': f"{fac_len} {round(circ - fac_len, 2)}",
                'adm_dash': f"{adm_len} {round(circ - adm_len, 2)}",
                'stu_offset': 0,
                'fac_offset': round(-stu_len, 2),
                'adm_offset': round(-(stu_len + fac_len), 2),
            }
            dept_stats = []
            for d in Department.objects.filter(is_active=True).order_by('code')[:8]:
                dept_stats.append({
                    'dept': d,
                    'programs': d.programs.filter(is_active=True).count(),
                    'faculty': d.faculty_members.filter(is_active=True).count(),
                    'courses': d.courses.filter(is_active=True).count(),
                    'students': StudentProfile.objects.filter(program__department=d, enrollment_status='ACTIVE').count(),
                })
            context['admin_dept_stats'] = dept_stats

        # 2. PRINCIPAL: Institutional Performance Chart + Dept Performance + Important Alerts
        elif role_code == Role.PRINCIPAL:
            raw_perf = [
                ('Enrollment', 90, enroll_pct),
                ('Attendance', 85, inst_att_pct),
                ('Results', 90, inst_pass_pct),
                ('Placement', 80, inst_placement_pct),
                ('NBA / OBE', 85, nba_readiness_pct or obe_pct),
            ]
            perf_bars = []
            for idx, (label, tgt, ach) in enumerate(raw_perf):
                x_base = 44 + idx * 88
                t_h = round((tgt / 100.0) * 130, 1)
                a_h = round((ach / 100.0) * 130, 1)
                perf_bars.append({
                    'label': label,
                    'target': tgt,
                    'achieved': ach,
                    'x_target': x_base,
                    'x_achieved': x_base + 22,
                    'x_center': x_base + 20,
                    'y_target': round(155 - t_h, 1),
                    'h_target': t_h,
                    'y_achieved': round(155 - a_h, 1),
                    'h_achieved': a_h,
                })
            context['principal_perf_bars'] = perf_bars
            dept_perf = []
            for d in Department.objects.filter(is_active=True).order_by('code')[:8]:
                d_att = AttendanceRecord.objects.filter(session__course_offering__course__department=d)
                d_tot = d_att.count()
                d_pres = d_att.filter(status__in=[AttendanceStatus.PRESENT, AttendanceStatus.ON_DUTY]).count()
                d_pct = round((d_pres / d_tot) * 100) if d_tot else None
                dept_perf.append({
                    'dept': d,
                    'students': StudentProfile.objects.filter(program__department=d, enrollment_status='ACTIVE').count(),
                    'faculty': d.faculty_members.filter(is_active=True).count(),
                    'courses': d.courses.filter(is_active=True).count(),
                    'att_pct': d_pct,
                    'attainment_runs': CourseAttainmentRun.objects.filter(is_latest=True, course_offering__course__department=d).count(),
                })
            context['principal_dept_perf'] = dept_perf

            alerts = []
            if context['pending_exam_drafts_count']:
                alerts.append(f"{context['pending_exam_drafts_count']} examination session(s) pending result publication.")
            if context['pending_sar_count']:
                alerts.append(f"{context['pending_sar_count']} NBA SAR draft snapshot(s) awaiting lock/sign-off.")
            if nba_items_missing:
                alerts.append(f"{nba_items_missing} NBA accreditation evidence item(s) marked Missing.")
            overdue_iqac = MeetingActionItem.objects.filter(
                status__in=[ActionItemStatus.OPEN, ActionItemStatus.IN_PROGRESS],
                target_date__lt=timezone.localdate()
            ).count()
            if overdue_iqac:
                alerts.append(f"{overdue_iqac} IQAC meeting action item(s) past due date.")
            context['principal_alerts'] = alerts

        # 3. HOD: Scoped Dept Overview, PO/CO Attainment, Course Allocation & Workload
        elif role_code == Role.HOD:
            hod_dept = profile.department or Department.objects.filter(is_active=True).first()
            context['hod_dept'] = hod_dept
            if hod_dept:
                context['hod_student_count'] = StudentProfile.objects.filter(
                    program__department=hod_dept, enrollment_status='ACTIVE'
                ).count()
                context['hod_faculty_count'] = FacultyProfile.objects.filter(
                    department=hod_dept, is_active=True
                ).count()
                context['hod_course_count'] = Course.objects.filter(
                    department=hod_dept, is_active=True
                ).count()
                dept_att_qs = AttendanceRecord.objects.filter(
                    session__course_offering__course__department=hod_dept
                )
                d_tot = dept_att_qs.count()
                d_pres = dept_att_qs.filter(status__in=[AttendanceStatus.PRESENT, AttendanceStatus.ON_DUTY]).count()
                context['hod_avg_attendance'] = round((d_pres / d_tot) * 100) if d_tot else 0
                dept_runs = CourseAttainmentRun.objects.filter(
                    is_latest=True, course_offering__course__department=hod_dept
                )
                context['hod_allocations'] = FacultyCourseAssignment.objects.filter(
                    course_offering__course__department=hod_dept,
                    course_offering__is_active=True
                ).select_related(
                    'faculty__user', 'course_offering__course', 'course_offering__semester', 'course_offering__section'
                )[:8]
                dept_fac_list = FacultyProfile.objects.filter(
                    department=hod_dept, is_active=True
                ).select_related('user')[:8]
                context['hod_workload'] = [
                    {
                        'faculty': f,
                        'courses_count': f.assignments.filter(course_offering__is_active=True).count(),
                        'weekly_hours': f.total_weekly_workload,
                    }
                    for f in dept_fac_list
                ]
            else:
                context['hod_student_count'] = 0
                context['hod_faculty_count'] = 0
                context['hod_course_count'] = 0
                context['hod_avg_attendance'] = 0
                dept_runs = CourseAttainmentRun.objects.none()
                context['hod_allocations'] = []
                context['hod_workload'] = []

            po_sums = {f"PO{i}": 0.0 for i in range(1, 12)}
            po_counts = {f"PO{i}": 0 for i in range(1, 12)}
            for run in dept_runs:
                mat = run.po_attainment_matrix or {}
                for i in range(1, 12):
                    k = f"PO{i}"
                    if k in mat and isinstance(mat[k], (int, float)):
                        po_sums[k] += float(mat[k])
                        po_counts[k] += 1
            po_bars = []
            has_po_data = any(po_counts.values())
            for idx in range(1, 12):
                k = f"PO{idx}"
                avg_val = round(po_sums[k] / po_counts[k], 2) if po_counts[k] else 0.0
                bar_h = round(min(130.0, (avg_val / 3.0) * 130.0), 1) if avg_val > 0 else 4.0
                po_bars.append({
                    'code': k,
                    'value': avg_val,
                    'x': 36 + (idx - 1) * 40,
                    'y': round(155 - bar_h, 1),
                    'h': bar_h,
                    'empty': po_counts[k] == 0,
                })
            context['hod_po_bars'] = po_bars
            context['hod_has_po_data'] = has_po_data

        # 4. FACULTY: Scoped Assigned Subjects, Today's Timetable, Performance & Pending Tasks
        elif role_code == Role.FACULTY:
            fac_profile = getattr(user, 'faculty_profile', None)
            if fac_profile:
                assignments = list(
                    FacultyCourseAssignment.objects.filter(faculty=fac_profile, course_offering__is_active=True)
                    .select_related('course_offering__course', 'course_offering__semester', 'course_offering__section')[:8]
                )
                fac_offerings = [a.course_offering for a in assignments]
                f_att_qs = AttendanceRecord.objects.filter(session__course_offering__in=fac_offerings)
                f_tot = f_att_qs.count()
                f_pres = f_att_qs.filter(status__in=[AttendanceStatus.PRESENT, AttendanceStatus.ON_DUTY]).count()
                fac_att_pct = round((f_pres / f_tot) * 100) if f_tot else 0

                today_wd = timezone.localdate().isoweekday()
                today_slots = list(
                    TimetableEntry.objects.filter(
                        faculty=fac_profile, is_active=True, time_slot__day_of_week=today_wd
                    ).select_related('course_offering__course', 'section', 'time_slot').order_by('time_slot__slot_number')
                )
                if today_slots:
                    context['faculty_schedule'] = today_slots
                    context['faculty_schedule_is_today'] = True
                else:
                    context['faculty_schedule'] = list(
                        TimetableEntry.objects.filter(faculty=fac_profile, is_active=True)
                        .select_related('course_offering__course', 'section', 'time_slot')
                        .order_by('time_slot__day_of_week', 'time_slot__slot_number')[:6]
                    )
                    context['faculty_schedule_is_today'] = False

                cie_qs = CourseCIEConsolidation.objects.filter(course_offering__in=fac_offerings)
                avg_cie = cie_qs.aggregate(avg_val=Avg('total_cie_mark'))['avg_val']
                context['faculty_avg_cie'] = f"{round(float(avg_cie), 1)}" if avg_cie is not None else "N/A"
                context['faculty_cie_pending'] = len([
                    off for off in fac_offerings
                    if not off.cie_records.filter(status__in=[CIEStatus.APPROVED, CIEStatus.FROZEN]).exists()
                ])
            else:
                fac_offerings = []
                fac_att_pct = 0
                context['faculty_schedule'] = []
                context['faculty_schedule_is_today'] = True
                context['faculty_avg_cie'] = "N/A"
                context['faculty_cie_pending'] = 0

            faculty_classes = []
            fac_stu_total = 0
            for off in fac_offerings:
                enr_cnt = off.student_enrollments.filter(is_active=True).count()
                fac_stu_total += enr_cnt
                faculty_classes.append({
                    'offering': off,
                    'code': off.course.code,
                    'title': off.course.title,
                    'section': off.section.name if off.section else 'All',
                    'students': enr_cnt,
                })
            context['faculty_classes'] = faculty_classes
            context['faculty_classes_count'] = len(faculty_classes)
            context['faculty_students_count'] = fac_stu_total
            context['faculty_att_pct'] = fac_att_pct

        # 5. STUDENT: Profile, Attendance, Semester, Timetable, CIE Marks, Results & Announcements
        elif role_code == Role.STUDENT:
            stu_profile = getattr(user, 'student_profile', None)
            context['stu_profile'] = stu_profile
            if stu_profile:
                s_att_qs = AttendanceRecord.objects.filter(student=stu_profile)
                s_tot = s_att_qs.count()
                s_pres = s_att_qs.filter(status__in=[AttendanceStatus.PRESENT, AttendanceStatus.ON_DUTY]).count()
                context['stu_att_pct'] = round((s_pres / s_tot) * 100) if s_tot else 0
                enrolls = list(
                    StudentCourseEnrollment.objects.filter(student=stu_profile, is_active=True)
                    .select_related('course_offering__course', 'course_offering__semester')[:6]
                )
                student_courses = []
                latest_sem = stu_profile.current_section.semester.number if stu_profile.current_section else 1
                for en in enrolls:
                    off = en.course_offering
                    fa = off.faculty_assignments.select_related('faculty__user').first()
                    fac_name = fa.faculty.full_name if fa else "Department Faculty"
                    student_courses.append({
                        'code': off.course.code,
                        'title': off.course.title,
                        'credits': off.course.credits,
                        'faculty': fac_name,
                    })
                    latest_sem = off.semester.number

                stu_results = list(
                    CourseExamResult.objects.filter(
                        student=stu_profile, is_latest=True, status=ResultPublicationState.PUBLISHED
                    ).select_related('course_offering__course', 'examination')[:6]
                )
                gp_rows = [r for r in stu_results if r.grade_point is not None]
                if gp_rows:
                    gp_sum = sum((r.grade_point or 0) * max(1, r.course_offering.course.credits) for r in gp_rows)
                    cr_sum = sum(max(1, r.course_offering.course.credits) for r in gp_rows)
                    context['stu_sgpa'] = f"{round(gp_sum / cr_sum, 2):.2f}" if cr_sum else "N/A"
                else:
                    context['stu_sgpa'] = "Pending"
                context['stu_semester'] = latest_sem
                context['student_courses'] = student_courses
                context['student_cie_records'] = list(
                    CourseCIEConsolidation.objects.filter(student=stu_profile)
                    .select_related('course_offering__course', 'policy')[:6]
                )
                context['student_exam_results'] = stu_results

                if stu_profile.current_section:
                    today_wd = timezone.localdate().isoweekday()
                    s_today = list(
                        TimetableEntry.objects.filter(
                            section=stu_profile.current_section, is_active=True, time_slot__day_of_week=today_wd
                        ).select_related('course_offering__course', 'faculty__user', 'time_slot').order_by('time_slot__slot_number')
                    )
                    if s_today:
                        context['student_timetable'] = s_today
                        context['student_timetable_is_today'] = True
                    else:
                        context['student_timetable'] = list(
                            TimetableEntry.objects.filter(section=stu_profile.current_section, is_active=True)
                            .select_related('course_offering__course', 'faculty__user', 'time_slot')
                            .order_by('time_slot__day_of_week', 'time_slot__slot_number')[:6]
                        )
                        context['student_timetable_is_today'] = False
                else:
                    context['student_timetable'] = []
                    context['student_timetable_is_today'] = True
            else:
                context['stu_att_pct'] = 0
                context['stu_sgpa'] = "N/A"
                context['stu_semester'] = 1
                context['student_courses'] = []
                context['student_cie_records'] = []
                context['student_exam_results'] = []
                context['student_timetable'] = []
                context['student_timetable_is_today'] = True

            # Visible published notices for this student
            pub_notices = Notice.objects.filter(status=NoticeStatus.PUBLISHED).order_by('-is_pinned', '-published_at')[:12]
            context['student_notices'] = [n for n in pub_notices if n.is_visible_to(user)][:4]

        # 6. EXAM CELL: Schedule, Marks Entry Status, Results Processing & Pending Queue
        elif role_code == Role.EXAM_CELL:
            context['exam_sessions_list'] = list(
                ExaminationSession.objects.select_related('academic_year').order_by('-start_date')[:6]
            )
            context['exam_cie_ready_count'] = CourseCIEConsolidation.objects.filter(
                status__in=[CIEStatus.APPROVED, CIEStatus.FROZEN]
            ).count()
            context['exam_cie_pending_count'] = CourseCIEConsolidation.objects.filter(
                status__in=[CIEStatus.DRAFT, CIEStatus.SUBMITTED]
            ).count()
            context['exam_draft_results_count'] = CourseExamResult.objects.filter(
                is_latest=True
            ).exclude(status=ResultPublicationState.PUBLISHED).count()
            context['exam_recent_results'] = list(
                CourseExamResult.objects.filter(is_latest=True)
                .select_related('examination', 'course_offering__course', 'student')[:6]
            )

        # 7. IQAC / NBA COORDINATOR: Accreditation Progress, CO/PO Attainment & Documentation
        elif role_code == Role.IQAC_NBA:
            context['nba_cycles_list'] = list(
                NBACycle.objects.select_related('program', 'scheme', 'cay_academic_year')[:4]
            )
            context['iqac_open_actions'] = list(
                MeetingActionItem.objects.filter(
                    status__in=[ActionItemStatus.OPEN, ActionItemStatus.IN_PROGRESS]
                ).select_related('meeting', 'assigned_to').order_by('target_date')[:5]
            )
            context['recent_attainment_runs'] = list(
                CourseAttainmentRun.objects.filter(is_latest=True)
                .select_related('course_offering__course', 'course_offering__course__scheme')[:5]
            )
            context['recent_sar_snapshots'] = list(
                SARDraftSnapshot.objects.select_related('cycle')[:5]
            )

        # 8. AUDITOR: Read-Only Audit Trail, Approved Runs & Compliance Snapshot
        else:
            context['auditor_approved_runs_count'] = CourseAttainmentRun.objects.filter(
                is_latest=True, status__in=[AttainmentRunStatus.APPROVED, AttainmentRunStatus.FROZEN]
            ).count()
            context['auditor_locked_sar_count'] = SARDraftSnapshot.objects.filter(is_locked=True).count()
            context['recent_sar_snapshots'] = list(
                SARDraftSnapshot.objects.select_related('cycle')[:4]
            )

        return context


class AuditLogListView(RoleRequiredMixin, ListView):
    """
    Protected audit trail viewer accessible only to Super Administrators and Auditors.
    """
    model = AuditEvent
    template_name = 'accounts/audit_log.html'
    context_object_name = 'events'
    paginate_by = 25
    allowed_roles = (Role.SUPER_ADMIN, Role.AUDITOR)

    def get_queryset(self):
        qs = AuditEvent.objects.all().select_related('user')
        search_query = self.request.GET.get('q', '').strip()
        action_filter = self.request.GET.get('action', '').strip()

        if search_query:
            qs = qs.filter(
                Q(username_snapshot__icontains=search_query) |
                Q(user__username__icontains=search_query) |
                Q(details__icontains=search_query) |
                Q(resource_type__icontains=search_query)
            )
        if action_filter:
            qs = qs.filter(action=action_filter)

        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['search_query'] = self.request.GET.get('q', '')
        context['action_filter'] = self.request.GET.get('action', '')
        context['action_choices'] = (
            AuditEvent.objects.order_by('action')
            .values_list('action', flat=True)
            .distinct()
        )
        return context


class ProfileView(LoginRequiredMixin, TemplateView):
    """
    View user's personal profile and role metadata.
    """
    template_name = 'accounts/profile.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        profile, _ = UserProfile.objects.get_or_create(user=self.request.user)
        context['profile'] = profile
        context['user_audits'] = AuditEvent.objects.filter(user=self.request.user)[:10]
        return context


# =========================================================================
# User Administration Views (Super Administrator & Principal only)
# =========================================================================

class UserListView(RoleRequiredMixin, ListView):
    """
    Institutional user roster, filterable by role, department, and USN/EMP ID.
    """
    model = User
    template_name = 'accounts/user_list.html'
    context_object_name = 'users_list'
    paginate_by = 20
    allowed_roles = (Role.SUPER_ADMIN, Role.PRINCIPAL)

    def get_queryset(self):
        qs = User.objects.select_related('profile', 'profile__department').order_by('username')
        role_filter = self.request.GET.get('role', '').strip()
        dept_filter = self.request.GET.get('dept', '').strip()
        search_q = self.request.GET.get('q', '').strip()

        if role_filter:
            qs = qs.filter(profile__role=role_filter)
        if dept_filter:
            qs = qs.filter(profile__department_id=dept_filter)
        if search_q:
            qs = qs.filter(
                Q(username__icontains=search_q) |
                Q(first_name__icontains=search_q) |
                Q(last_name__icontains=search_q) |
                Q(email__icontains=search_q) |
                Q(profile__employee_or_usn__icontains=search_q)
            )
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['roles'] = Role.choices
        context['departments'] = Department.objects.filter(is_active=True)
        context['selected_role'] = self.request.GET.get('role', '')
        context['selected_dept'] = self.request.GET.get('dept', '')
        context['search_q'] = self.request.GET.get('q', '')
        return context


class UserCreateView(RoleRequiredMixin, CreateView):
    """
    Administrative account creation with institutional role and department assignment.
    """
    model = User
    form_class = UserCreateForm
    template_name = 'accounts/user_form.html'
    success_url = reverse_lazy('accounts:user_list')
    allowed_roles = (Role.SUPER_ADMIN, Role.PRINCIPAL)

    def form_valid(self, form):
        response = super().form_valid(form)
        user = self.object
        AuditEvent.log(
            action='USER_CREATED',
            user=self.request.user,
            request=self.request,
            resource_type='auth.User',
            resource_id=str(user.pk),
            details=f"Created user '{user.username}' with role '{user.profile.get_role_display()}' in department '{user.profile.department_name}'."
        )
        messages.success(self.request, f"User account '{user.username}' created successfully.")
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['is_create'] = True
        return context


class UserUpdateView(RoleRequiredMixin, UpdateView):
    """
    Administrative edit view for user roles, department affiliations, and active status.
    """
    model = User
    form_class = UserUpdateForm
    template_name = 'accounts/user_form.html'
    success_url = reverse_lazy('accounts:user_list')
    allowed_roles = (Role.SUPER_ADMIN, Role.PRINCIPAL)

    def form_valid(self, form):
        old_role = self.object.profile.role
        response = super().form_valid(form)
        new_role = self.object.profile.role

        details = f"Updated user '{self.object.username}'."
        action = 'USER_UPDATED'
        if old_role != new_role:
            action = 'ROLE_CHANGED'
            details += f" Role changed from '{old_role}' to '{new_role}'."

        AuditEvent.log(
            action=action,
            user=self.request.user,
            request=self.request,
            resource_type='auth.User',
            resource_id=str(self.object.pk),
            details=details
        )
        messages.success(self.request, f"User account '{self.object.username}' updated successfully.")
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['is_create'] = False
        context['target_user'] = self.object
        return context


class AccessControlMatrixView(RoleRequiredMixin, TemplateView):
    """
    Super Administrator interface to configure per-role module access policies.
    Directly controls both left-sidebar visibility and server-side route permissions.
    """
    template_name = 'accounts/access_control.html'
    allowed_roles = (Role.SUPER_ADMIN,)

    def _configurable_roles(self):
        return [(code, label) for code, label in Role.choices if code != Role.SUPER_ADMIN]

    def get_context_data(self, **kwargs):
        from apps.accounts.module_access import ERP_MODULES, get_role_effective_modules
        ctx = super().get_context_data(**kwargs)
        roles = self._configurable_roles()
        role_effective = {code: get_role_effective_modules(code) for code, _ in roles}

        matrix_rows = []
        for mod in ERP_MODULES:
            row_cells = []
            for r_code, r_label in roles:
                row_cells.append({
                    'role_code': r_code,
                    'role_label': r_label,
                    'enabled': mod['key'] in role_effective[r_code],
                })
            matrix_rows.append({
                'key': mod['key'],
                'label': mod['label'],
                'section': mod['section'],
                'icon': mod['icon'],
                'cells': row_cells,
            })

        ctx['roles'] = roles
        ctx['matrix_rows'] = matrix_rows
        return ctx

    def post(self, request, *args, **kwargs):
        from apps.accounts.models import RoleModuleAccess
        from apps.accounts.module_access import ALL_MODULE_KEYS, DEFAULT_ROLE_MODULES

        if request.POST.get('action') == 'reset_defaults':
            RoleModuleAccess.objects.all().delete()
            AuditEvent.log(
                action='ACCESS_CONTROL_RESET',
                user=request.user,
                request=request,
                resource_type='RoleModuleAccess',
                details="Super Admin reset role module permissions to system defaults."
            )
            messages.info(request, "Role module permissions restored to system defaults.")
            return redirect('accounts:access_control')

        roles = self._configurable_roles()
        changes = 0
        for r_code, _ in roles:
            for mod_key in ALL_MODULE_KEYS:
                field_name = f"perm_{r_code}__{mod_key}"
                desired = field_name in request.POST
                default_val = mod_key in DEFAULT_ROLE_MODULES.get(r_code, set())

                if desired == default_val:
                    # Remove override if matches system default
                    deleted, _ = RoleModuleAccess.objects.filter(role=r_code, module_key=mod_key).delete()
                    changes += deleted
                else:
                    obj, created = RoleModuleAccess.objects.update_or_create(
                        role=r_code,
                        module_key=mod_key,
                        defaults={'is_enabled': desired, 'updated_by': request.user}
                    )
                    changes += 1

        AuditEvent.log(
            action='ACCESS_CONTROL_UPDATED',
            user=request.user,
            request=request,
            resource_type='RoleModuleAccess',
            details=f"Admin updated Role x Module access matrix ({changes} override updates)."
        )
        messages.success(request, "Role-based module permissions saved. Visible navigation and access control updated immediately.")
        return redirect('accounts:access_control')
