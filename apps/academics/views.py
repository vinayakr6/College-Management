"""
Views for course catalogue and course offerings.
"""

from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import ListView, DetailView, CreateView, UpdateView
from django.urls import reverse_lazy, reverse
from django.db.models import Q
from django.contrib import messages
from .models import Course, CourseOffering, CourseType
from .forms import CourseForm, CourseOfferingForm
from apps.institution.models import Department, AcademicRegulationScheme, AcademicYear, Semester
from apps.accounts.permissions import RoleRequiredMixin, has_role
from apps.accounts.models import Role, AuditEvent


class CourseListView(LoginRequiredMixin, ListView):
    model = Course
    template_name = 'academics/course_list.html'
    context_object_name = 'courses'
    paginate_by = 25

    def get_queryset(self):
        from django.db.models import Count

        qs = (
            Course.objects
            .select_related('department', 'scheme')
            .annotate(co_count=Count('course_outcomes', filter=Q(course_outcomes__is_active=True), distinct=True))
            .order_by('scheme__scheme_year', 'code')
        )
        dept_f = self.request.GET.get('dept', '').strip()
        scheme_f = self.request.GET.get('scheme', '').strip()
        prog_f = self.request.GET.get('program', '').strip()
        sem_f = self.request.GET.get('semester', '').strip()
        type_f = self.request.GET.get('type', '').strip()
        common_f = self.request.GET.get('common', '').strip()
        search_q = self.request.GET.get('q', '').strip()

        if dept_f:
            qs = qs.filter(department_id=dept_f)
        if scheme_f:
            qs = qs.filter(scheme_id=scheme_f)
        if prog_f:
            qs = qs.filter(program_mappings__program_id=prog_f)
        if sem_f and sem_f.isdigit():
            qs = qs.filter(program_mappings__semester_number=int(sem_f))
        if type_f:
            qs = qs.filter(course_type=type_f)
        if common_f == '1':
            qs = qs.filter(is_common_course=True)
        elif common_f == 'withdrawn':
            qs = qs.filter(is_withdrawn=True)
        if search_q:
            qs = qs.filter(
                Q(code__icontains=search_q) |
                Q(title__icontains=search_q) |
                Q(syllabus_summary__icontains=search_q) |
                Q(vtu_stream_scope__icontains=search_q)
            )
        if prog_f or sem_f:
            qs = qs.distinct()
        return qs

    def get_context_data(self, **kwargs):
        from apps.institution.models import Program

        context = super().get_context_data(**kwargs)
        context['departments'] = Department.objects.filter(is_active=True).order_by('code')
        context['schemes'] = AcademicRegulationScheme.objects.order_by('-scheme_year')
        context['programs'] = Program.objects.filter(is_active=True).order_by('code')
        context['semester_choices'] = list(range(1, 9))
        context['course_types'] = CourseType.choices
        context['selected_dept'] = self.request.GET.get('dept', '')
        context['selected_scheme'] = self.request.GET.get('scheme', '')
        context['selected_program'] = self.request.GET.get('program', '')
        context['selected_semester'] = self.request.GET.get('semester', '')
        context['selected_type'] = self.request.GET.get('type', '')
        context['selected_common'] = self.request.GET.get('common', '')
        context['search_q'] = self.request.GET.get('q', '')
        context['can_manage_courses'] = has_role(
            self.request.user, Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD
        )
        return context


class CourseDetailView(LoginRequiredMixin, DetailView):
    model = Course
    template_name = 'academics/course_detail.html'
    context_object_name = 'course'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['offerings'] = self.object.offerings.select_related(
            'academic_year', 'semester', 'section'
        ).prefetch_related('faculty_assignments__faculty__user')
        context['program_mappings'] = self.object.program_mappings.select_related(
            'program', 'program__department'
        ).order_by('program__code', 'semester_number', 'cycle')
        context['course_outcomes'] = self.object.course_outcomes.filter(is_active=True).order_by('number')
        context['has_syllabus_data'] = bool(
            self.object.syllabus_modules
            or self.object.course_objectives
            or self.object.practical_details
            or self.object.textbooks
            or self.object.reference_books
        )
        context['can_manage_courses'] = has_role(
            self.request.user, Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD
        )
        return context


class CurriculumExplorerView(LoginRequiredMixin, __import__('django.views.generic', fromlist=['TemplateView']).TemplateView):
    """
    Interactive VTU Curriculum & Syllabus Explorer partitioned cleanly by Regulation Scheme
    (2022 12-PO vs 2025 11-PO), B.E. Branch/Program, Semester (1-8), and Cycle/Track.
    Displays shared/common courses cleanly without duplication, highlights unpublished/scheme-only
    slots transparently, and surfaces 8th-semester NPTEL MOOC electives.
    """
    template_name = 'academics/curriculum_explorer.html'

    UNPUBLISHED_NOTICES = {
        (2025, 'BE-ECE'): (
            "VTU Official Portal Status (2025 Scheme — EC): Individual schemes and syllabus PDFs "
            "for Semesters I–IV are imported verbatim. Semesters V–VIII have not yet been published on vtu.ac.in."
        ),
        (2025, 'BE-ME'): (
            "VTU Official Portal Status (2025 Scheme — ME): Individual schemes and syllabus PDFs "
            "for Semesters I–IV are imported verbatim. Semesters V–VIII have not yet been published on vtu.ac.in."
        ),
        (2025, 'BE-CV'): (
            "VTU Official Portal Status (2025 Scheme — CV): Individual schemes and syllabus PDFs "
            "for Semesters I–IV are imported verbatim. Semesters V–VIII have not yet been published on vtu.ac.in."
        ),
        (2025, 'BE-EEE'): (
            "VTU Official Portal Status (2025 Scheme — EE): Individual schemes and syllabus PDFs "
            "for Semesters I–IV are imported verbatim. Semesters V–VIII have not yet been published on vtu.ac.in."
        ),
        (2025, 'BE-CSE'): (
            "VTU Official Portal Status (2025 Scheme — CS): Semesters I–III have published syllabus PDFs; "
            "Semesters IV–VIII list official scheme-prescribed slots and course codes from 34csesch.pdf "
            "whose individual subject syllabus PDFs await VTU publication."
        ),
        (2025, 'BE-CSE-AIML'): (
            "VTU Official Portal Status (2025 Scheme — CI): Semesters I–III have published syllabus PDFs; "
            "Semesters IV–VIII list official scheme-prescribed slots and course codes from 34cseaimlsch.pdf "
            "whose individual subject syllabus PDFs await VTU publication."
        ),
    }

    def get_context_data(self, **kwargs):
        from django.db.models import Count, Q
        from apps.academics.models import (
            CurriculumCycle, MOOCElectiveOption, ProgramCurriculumCourse,
        )
        from apps.institution.models import AcademicRegulationScheme, Program

        context = super().get_context_data(**kwargs)
        schemes = list(AcademicRegulationScheme.objects.filter(scheme_year__in=[2025, 2022]).order_by('-scheme_year'))
        if not schemes:
            schemes = list(AcademicRegulationScheme.objects.order_by('-scheme_year'))

        vtu_prog_qs = Program.objects.filter(is_active=True).select_related('department').order_by('code')
        preferred_order = ['BE-CSE', 'BE-CSE-AIML', 'BE-ECE', 'BE-EEE', 'BE-ME', 'BE-CV']
        all_progs = list(vtu_prog_qs)
        vtu_progs = [p for code in preferred_order for p in all_progs if p.code == code]
        for p in all_progs:
            if p not in vtu_progs:
                vtu_progs.append(p)

        req = self.request.GET
        scheme_param = req.get('scheme', '').strip()
        prog_param = req.get('program', '').strip()
        sem_param = req.get('semester', '').strip()
        cycle_param = req.get('cycle', '').strip()
        search_q = req.get('q', '').strip()

        selected_scheme = None
        if scheme_param:
            if scheme_param.isdigit():
                selected_scheme = next((s for s in schemes if str(s.pk) == scheme_param or str(s.scheme_year) == scheme_param), None)
        if not selected_scheme and schemes:
            selected_scheme = next((s for s in schemes if s.scheme_year == 2025), schemes[0])

        selected_program = None
        if prog_param:
            selected_program = next((p for p in vtu_progs if str(p.pk) == prog_param or p.code.upper() == prog_param.upper()), None)
        if not selected_program and vtu_progs:
            selected_program = next((p for p in vtu_progs if p.code == 'BE-CSE'), vtu_progs[0])

        selected_sem = int(sem_param) if sem_param.isdigit() and 1 <= int(sem_param) <= 8 else None

        entries_qs = ProgramCurriculumCourse.objects.none()
        mooc_electives = []
        if selected_scheme and selected_program:
            entries_qs = (
                ProgramCurriculumCourse.objects
                .filter(scheme=selected_scheme, program=selected_program)
                .select_related('course', 'course__department', 'scheme', 'program')
                .annotate(co_count=Count('course__course_outcomes', filter=Q(course__course_outcomes__is_active=True), distinct=True))
                .order_by('semester_number', 'cycle', 'slot_label', 'course__code')
            )
            if selected_sem:
                entries_qs = entries_qs.filter(semester_number=selected_sem)
            if cycle_param:
                entries_qs = entries_qs.filter(cycle=cycle_param)
            if search_q:
                entries_qs = entries_qs.filter(
                    Q(course__code__icontains=search_q)
                    | Q(course__title__icontains=search_q)
                    | Q(elective_group__icontains=search_q)
                    | Q(course_category__icontains=search_q)
                )

            if selected_sem in (None, 8) and selected_scheme.scheme_year == 2022:
                mooc_qs = MOOCElectiveOption.objects.filter(
                    scheme=selected_scheme,
                    program=selected_program,
                ).order_by('course_title')
                if search_q:
                    mooc_qs = mooc_qs.filter(
                        Q(course_title__icontains=search_q) | Q(sme_name__icontains=search_q)
                    )
                mooc_electives = list(mooc_qs)

        entries = list(entries_qs)
        sem_buckets = {}
        for entry in entries:
            sem_buckets.setdefault(entry.semester_number, []).append(entry)

        semester_groups = []
        for sem_num in sorted(sem_buckets.keys()):
            items = sem_buckets[sem_num]
            pub_count = sum(1 for i in items if i.has_published_syllabus)
            mand_count = sum(1 for i in items if i.is_mandatory)
            # Sum mandatory credits deduplicated by course for Physics vs Chemistry cycle view clarity
            seen_mand_courses = {}
            for i in items:
                if i.is_mandatory and i.cycle != CurriculumCycle.CHEMISTRY and i.course_id not in seen_mand_courses:
                    seen_mand_courses[i.course_id] = i.effective_credits
            semester_groups.append({
                'semester_number': sem_num,
                'items': items,
                'total_count': len(items),
                'mandatory_count': mand_count,
                'elective_count': len(items) - mand_count,
                'published_count': pub_count,
                'scheme_only_count': len(items) - pub_count,
                'mandatory_credits_est': sum(seen_mand_courses.values()),
            })

        total_published = sum(1 for i in entries if i.has_published_syllabus)
        common_count = sum(1 for i in entries if i.course.is_common_course)
        withdrawn_count = sum(1 for i in entries if i.course.is_withdrawn)

        portal_notice = ''
        if selected_scheme and selected_program:
            portal_notice = self.UNPUBLISHED_NOTICES.get((selected_scheme.scheme_year, selected_program.code), '')

        context.update({
            'schemes': schemes,
            'programs': vtu_progs,
            'semester_choices': list(range(1, 9)),
            'cycle_choices': CurriculumCycle.choices,
            'selected_scheme': selected_scheme,
            'selected_program': selected_program,
            'selected_sem': selected_sem,
            'selected_cycle': cycle_param,
            'search_q': search_q,
            'semester_groups': semester_groups,
            'mooc_electives': mooc_electives,
            'total_entries': len(entries),
            'total_published': total_published,
            'total_scheme_only': len(entries) - total_published,
            'common_count': common_count,
            'withdrawn_count': withdrawn_count,
            'portal_notice': portal_notice,
            'can_manage_courses': has_role(
                self.request.user, Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD
            ),
        })
        return context


class CourseCreateView(RoleRequiredMixin, CreateView):
    model = Course
    form_class = CourseForm
    template_name = 'academics/course_form.html'
    success_url = reverse_lazy('academics:course_list')
    allowed_roles = (Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD)

    def form_valid(self, form):
        response = super().form_valid(form)
        course = self.object
        AuditEvent.log(
            action='COURSE_CREATED',
            user=self.request.user,
            request=self.request,
            resource_type='academics.Course',
            resource_id=str(course.pk),
            details=f"Created course '{course.code}: {course.title}' under '{course.scheme.name}'."
        )
        messages.success(self.request, f"Course '{course.code}' registered successfully.")
        return response


class CourseUpdateView(RoleRequiredMixin, UpdateView):
    model = Course
    form_class = CourseForm
    template_name = 'academics/course_form.html'
    allowed_roles = (Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD)

    def get_success_url(self):
        return reverse('academics:course_detail', kwargs={'pk': self.object.pk})

    def form_valid(self, form):
        response = super().form_valid(form)
        course = self.object
        AuditEvent.log(
            action='COURSE_UPDATED',
            user=self.request.user,
            request=self.request,
            resource_type='academics.Course',
            resource_id=str(course.pk),
            details=f"Updated course '{course.code}: {course.title}'."
        )
        messages.success(self.request, f"Course '{course.code}' updated successfully.")
        return response


class CourseOfferingListView(LoginRequiredMixin, ListView):
    model = CourseOffering
    template_name = 'academics/offering_list.html'
    context_object_name = 'offerings'
    paginate_by = 25

    def get_queryset(self):
        qs = CourseOffering.objects.select_related(
            'course', 'course__department', 'course__scheme',
            'academic_year', 'semester', 'section'
        ).prefetch_related('faculty_assignments__faculty__user').order_by(
            '-academic_year__start_date', 'semester__number', 'course__code'
        )
        ay_f = self.request.GET.get('academic_year', '').strip()
        dept_f = self.request.GET.get('dept', '').strip()

        if ay_f:
            qs = qs.filter(academic_year_id=ay_f)
        if dept_f:
            qs = qs.filter(course__department_id=dept_f)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['academic_years'] = AcademicYear.objects.all()
        context['departments'] = Department.objects.filter(is_active=True)
        context['selected_ay'] = self.request.GET.get('academic_year', '')
        context['selected_dept'] = self.request.GET.get('dept', '')
        context['can_manage_offerings'] = has_role(
            self.request.user, Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD
        )
        return context


class CourseOfferingCreateView(RoleRequiredMixin, CreateView):
    model = CourseOffering
    form_class = CourseOfferingForm
    template_name = 'academics/offering_form.html'
    success_url = reverse_lazy('academics:offering_list')
    allowed_roles = (Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD)

    def form_valid(self, form):
        response = super().form_valid(form)
        offering = self.object
        AuditEvent.log(
            action='COURSE_OFFERING_CREATED',
            user=self.request.user,
            request=self.request,
            resource_type='academics.CourseOffering',
            resource_id=str(offering.pk),
            details=f"Created offering for '{offering.course.code}' in '{offering.academic_year.name}'."
        )
        messages.success(self.request, f"Course offering created successfully.")
        return response
