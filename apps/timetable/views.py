from django.views.generic import ListView, CreateView, UpdateView, DeleteView, View, TemplateView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.shortcuts import get_object_or_404, redirect
from django.contrib import messages
from django.http import JsonResponse
from apps.accounts.permissions import RoleRequiredMixin
from apps.accounts.models import Role, log_audit_event
from apps.institution.models import AcademicYear, Semester, Section
from apps.faculty.models import FacultyProfile
from apps.students.models import StudentProfile
from apps.academics.models import CourseOffering
from .models import AcademicCalendarEvent, TimeSlot, TimetableEntry, DayOfWeek
from .forms import AcademicCalendarEventForm, TimeSlotForm, TimetableEntryForm


class AcademicCalendarListView(LoginRequiredMixin, ListView):
    model = AcademicCalendarEvent
    template_name = 'timetable/calendar.html'
    context_object_name = 'events'

    def get_queryset(self):
        qs = AcademicCalendarEvent.objects.select_related('academic_year', 'semester').all()
        ay_id = self.request.GET.get('academic_year')
        event_type = self.request.GET.get('event_type')
        if ay_id:
            qs = qs.filter(academic_year_id=ay_id)
        if event_type:
            qs = qs.filter(event_type=event_type)
        return qs.order_by('start_date')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['academic_years'] = AcademicYear.objects.all().order_by('-start_date')
        ctx['selected_ay'] = self.request.GET.get('academic_year')
        ctx['selected_type'] = self.request.GET.get('event_type')
        ctx['event_types'] = AcademicCalendarEvent._meta.get_field('event_type').choices
        return ctx


class AcademicCalendarCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD]
    model = AcademicCalendarEvent
    form_class = AcademicCalendarEventForm
    template_name = 'timetable/calendar_form.html'
    success_url = reverse_lazy('timetable:calendar_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='AcademicCalendarEvent',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Created academic calendar event: {self.object.title} ({self.object.academic_year.name})"
        )
        messages.success(self.request, f"Calendar event '{self.object.title}' added successfully.")
        return response


class AcademicCalendarUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD]
    model = AcademicCalendarEvent
    form_class = AcademicCalendarEventForm
    template_name = 'timetable/calendar_form.html'
    success_url = reverse_lazy('timetable:calendar_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        log_audit_event(
            action='UPDATE',
            model_name='AcademicCalendarEvent',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Updated calendar event: {self.object.title}"
        )
        messages.success(self.request, f"Calendar event '{self.object.title}' updated successfully.")
        return response


class AcademicCalendarDeleteView(RoleRequiredMixin, DeleteView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD]
    model = AcademicCalendarEvent
    template_name = 'timetable/calendar_confirm_delete.html'
    success_url = reverse_lazy('timetable:calendar_list')

    def delete(self, request, *args, **kwargs):
        obj = self.get_object()
        log_audit_event(
            action='DELETE',
            model_name='AcademicCalendarEvent',
            object_id=str(obj.pk),
            object_repr=str(obj),
            user=request.user,
            details=f"Deleted calendar event: {obj.title}"
        )
        messages.success(request, f"Calendar event '{obj.title}' deleted successfully.")
        return super().delete(request, *args, **kwargs)


class TimetableGridView(LoginRequiredMixin, TemplateView):
    """
    Weekly timetable matrix viewer with dual mode:
    1. By Section (shows weekly schedule for a class section)
    2. By Faculty (shows weekly teaching timetable for a faculty member)
    """
    template_name = 'timetable/timetable_grid.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        profile = getattr(user, 'profile', None)

        mode = self.request.GET.get('mode', 'section')
        section_id = self.request.GET.get('section')
        faculty_id = self.request.GET.get('faculty')
        ay_id = self.request.GET.get('academic_year')

        # Academic Years
        academic_years = AcademicYear.objects.all().order_by('-start_date')
        selected_ay = None
        if ay_id:
            selected_ay = AcademicYear.objects.filter(pk=ay_id).first()
        if not selected_ay:
            selected_ay = AcademicYear.objects.filter(is_current=True).first() or academic_years.first()

        sections = Section.objects.select_related('cohort__program', 'semester').all().order_by('cohort__program__code', 'semester__number', 'name')
        faculty_list = FacultyProfile.objects.select_related('user', 'department').filter(is_active=True).order_by('department__code', 'user__first_name')

        # Auto-detect default view for Student or Faculty
        if profile and profile.role == Role.STUDENT and hasattr(user, 'student_profile'):
            student = user.student_profile
            mode = 'section'
            if not section_id and student.current_section:
                section_id = str(student.current_section.id)

        elif profile and profile.role == Role.FACULTY and hasattr(user, 'faculty_profile'):
            if not faculty_id and not section_id:
                mode = 'faculty'
                faculty_id = str(user.faculty_profile.id)

        selected_section = None
        selected_faculty = None

        entries = TimetableEntry.objects.filter(is_active=True)
        if selected_ay:
            entries = entries.filter(academic_year=selected_ay)

        if mode == 'faculty' and faculty_id:
            selected_faculty = get_object_or_404(FacultyProfile, pk=faculty_id)
            entries = entries.filter(faculty=selected_faculty)
        elif section_id:
            mode = 'section'
            selected_section = get_object_or_404(Section, pk=section_id)
            entries = entries.filter(section=selected_section)
        else:
            # Fallback to first section if available
            first_sec = sections.first()
            if first_sec:
                selected_section = first_sec
                entries = entries.filter(section=first_sec)

        entries = entries.select_related(
            'course_offering__course',
            'faculty__user',
            'time_slot',
            'section',
            'semester'
        )

        # Build schedule matrix: day -> slot_number -> entry
        # Get canonical slot numbers across the week
        all_slots = TimeSlot.objects.all().order_by('day_of_week', 'slot_number')
        slot_numbers = sorted(list(set(all_slots.values_list('slot_number', flat=True))))
        if not slot_numbers:
            slot_numbers = [1, 2, 3, 4, 5, 6, 7]

        # Map entries by (day_of_week, slot_number)
        entry_map = {}
        for e in entries:
            key = (e.time_slot.day_of_week, e.time_slot.slot_number)
            entry_map[key] = e

        # Slot metadata header (label/time info per period)
        slot_headers = []
        for snum in slot_numbers:
            sample_slot = all_slots.filter(slot_number=snum).first()
            if sample_slot:
                time_range = f"{sample_slot.start_time.strftime('%H:%M')} - {sample_slot.end_time.strftime('%H:%M')}"
                slot_headers.append({
                    'slot_number': snum,
                    'time_range': time_range,
                    'is_recess': sample_slot.is_recess_or_lunch,
                    'label': sample_slot.label or f"Period {snum}"
                })
            else:
                slot_headers.append({
                    'slot_number': snum,
                    'time_range': '',
                    'is_recess': False,
                    'label': f"Period {snum}"
                })

        # Construct weekly matrix rows
        grid_rows = []
        days = DayOfWeek.choices  # (1, 'Monday'), ... (6, 'Saturday')
        for day_val, day_name in days:
            row_cells = []
            for snum in slot_numbers:
                entry = entry_map.get((day_val, snum))
                slot_obj = all_slots.filter(day_of_week=day_val, slot_number=snum).first()
                row_cells.append({
                    'slot_number': snum,
                    'slot': slot_obj,
                    'entry': entry,
                    'is_recess': slot_obj.is_recess_or_lunch if slot_obj else False,
                })
            grid_rows.append({
                'day_val': day_val,
                'day_name': day_name,
                'cells': row_cells,
            })

        ctx.update({
            'mode': mode,
            'academic_years': academic_years,
            'selected_ay': selected_ay,
            'sections': sections,
            'selected_section': selected_section,
            'faculty_list': faculty_list,
            'selected_faculty': selected_faculty,
            'slot_headers': slot_headers,
            'grid_rows': grid_rows,
            'can_manage': profile and profile.role in [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD],
        })
        return ctx


class TimetableEntryCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD]
    model = TimetableEntry
    form_class = TimetableEntryForm
    template_name = 'timetable/entry_form.html'
    success_url = reverse_lazy('timetable:grid')

    def get_initial(self):
        initial = super().get_initial()
        if 'section' in self.request.GET:
            initial['section'] = self.request.GET.get('section')
        if 'academic_year' in self.request.GET:
            initial['academic_year'] = self.request.GET.get('academic_year')
        if 'time_slot' in self.request.GET:
            initial['time_slot'] = self.request.GET.get('time_slot')
        return initial

    def form_valid(self, form):
        response = super().form_valid(form)
        log_audit_event(
            action='CREATE',
            model_name='TimetableEntry',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Created timetable entry for {self.object.section.name} - {self.object.course_offering.course.code}"
        )
        messages.success(self.request, f"Timetable entry added successfully.")
        return response


class TimetableEntryUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD]
    model = TimetableEntry
    form_class = TimetableEntryForm
    template_name = 'timetable/entry_form.html'
    success_url = reverse_lazy('timetable:grid')

    def form_valid(self, form):
        response = super().form_valid(form)
        log_audit_event(
            action='UPDATE',
            model_name='TimetableEntry',
            object_id=str(self.object.pk),
            object_repr=str(self.object),
            user=self.request.user,
            details=f"Updated timetable entry {self.object.pk}"
        )
        messages.success(self.request, f"Timetable entry updated successfully.")
        return response


class TimetableEntryDeleteView(RoleRequiredMixin, DeleteView):
    allowed_roles = [Role.SUPER_ADMIN, Role.PRINCIPAL, Role.HOD]
    model = TimetableEntry
    template_name = 'timetable/entry_confirm_delete.html'
    success_url = reverse_lazy('timetable:grid')

    def delete(self, request, *args, **kwargs):
        obj = self.get_object()
        log_audit_event(
            action='DELETE',
            model_name='TimetableEntry',
            object_id=str(obj.pk),
            object_repr=str(obj),
            user=request.user,
            details=f"Deleted timetable entry for {obj.section.name} - {obj.course_offering.course.code}"
        )
        messages.success(request, f"Timetable entry removed.")
        return super().delete(request, *args, **kwargs)


class TimetableConflictCheckAPIView(LoginRequiredMixin, View):
    """
    AJAX endpoint for pre-validating timetable conflicts before form submission.
    """
    def get(self, request, *args, **kwargs):
        ay_id = request.GET.get('academic_year')
        slot_id = request.GET.get('time_slot')
        faculty_id = request.GET.get('faculty')
        section_id = request.GET.get('section')
        room = request.GET.get('room_number', '').strip()
        entry_id = request.GET.get('entry_id')

        conflicts = []

        if ay_id and slot_id:
            base_qs = TimetableEntry.objects.filter(academic_year_id=ay_id, time_slot_id=slot_id, is_active=True)
            if entry_id:
                base_qs = base_qs.exclude(pk=entry_id)

            if faculty_id:
                clash = base_qs.filter(faculty_id=faculty_id).first()
                if clash:
                    conflicts.append(
                        f"Faculty Collision: Faculty is already assigned to {clash.course_offering.course.code} "
                        f"in Section {clash.section.name} (Room {clash.room_number}) during this slot."
                    )

            if section_id:
                clash = base_qs.filter(section_id=section_id).first()
                if clash:
                    conflicts.append(
                        f"Section Collision: Section {clash.section.name} already has {clash.course_offering.course.code} "
                        f"scheduled at this slot."
                    )

            if room:
                clash = base_qs.filter(room_number__iexact=room).first()
                if clash:
                    conflicts.append(
                        f"Room Collision: Room '{room}' is already booked by Section {clash.section.name} "
                        f"for {clash.course_offering.course.code} at this slot."
                    )

        return JsonResponse({
            'has_conflict': len(conflicts) > 0,
            'conflicts': conflicts
        })
