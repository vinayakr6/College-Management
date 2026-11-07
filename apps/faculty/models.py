"""
Models for faculty records, academic designations, and faculty-course teaching workload assignments.
"""

from django.db import models
from django.contrib.auth.models import User
from django.utils.translation import gettext_lazy as _
from apps.institution.models import Department
from apps.academics.models import CourseOffering


class FacultyDesignation(models.TextChoices):
    PROFESSOR = 'PROF', _('Professor')
    ASSOCIATE_PROF = 'ASSOC', _('Associate Professor')
    ASSISTANT_PROF = 'ASST', _('Assistant Professor')
    ADJUNCT = 'ADJ', _('Adjunct Professor')
    VISITING = 'VIS', _('Visiting Faculty')


class FacultyProfile(models.Model):
    """
    Academic faculty member profile linked to an institutional user account.
    """
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='faculty_profile'
    )
    employee_id = models.CharField(
        max_length=50,
        unique=True,
        db_index=True,
        help_text=_("Official College Employee ID, e.g. EMP-CSE-012")
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name='faculty_members'
    )
    designation = models.CharField(
        max_length=10,
        choices=FacultyDesignation.choices,
        default=FacultyDesignation.ASSISTANT_PROF
    )
    qualification = models.CharField(
        max_length=150,
        help_text=_("Highest academic degree, e.g. Ph.D. in Computer Science, M.Tech. in Software Eng.")
    )
    date_of_joining = models.DateField()
    specialization = models.CharField(
        max_length=200,
        blank=True,
        help_text=_("Research & teaching areas, e.g. Artificial Intelligence, Cloud Computing")
    )
    is_hod = models.BooleanField(
        default=False,
        help_text=_("Whether this faculty currently serves as Head of Department.")
    )
    is_active = models.BooleanField(
        default=True,
        help_text=_("Active teaching staff status.")
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['department', 'designation', 'user__first_name']
        verbose_name = _("Faculty Profile")
        verbose_name_plural = _("Faculty Profiles")

    def __str__(self):
        name = self.user.get_full_name() or self.user.username
        return f"{name} ({self.get_designation_display()}, {self.department.code}) [{self.employee_id}]"

    @property
    def full_name(self):
        return self.user.get_full_name() or self.user.username

    @property
    def email(self):
        return self.user.email

    @property
    def total_weekly_workload(self):
        return sum(a.weekly_hours for a in self.assignments.filter(course_offering__is_active=True))


class AssignmentRole(models.TextChoices):
    PRIMARY = 'PRIMARY', _('Primary Theory Instructor')
    LAB = 'LAB', _('Laboratory In-Charge / Practical Faculty')
    CO_FACULTY = 'CO', _('Co-Instructor / Tutorial Faculty')


class FacultyCourseAssignment(models.Model):
    """
    Assignment of a faculty member to teach a CourseOffering in an academic session.
    """
    faculty = models.ForeignKey(
        FacultyProfile,
        on_delete=models.CASCADE,
        related_name='assignments'
    )
    course_offering = models.ForeignKey(
        CourseOffering,
        on_delete=models.CASCADE,
        related_name='faculty_assignments'
    )
    role = models.CharField(
        max_length=10,
        choices=AssignmentRole.choices,
        default=AssignmentRole.PRIMARY
    )
    weekly_hours = models.PositiveSmallIntegerField(
        default=4,
        help_text=_("Assigned contact hours per week contributing to faculty workload.")
    )
    is_approved_by_hod = models.BooleanField(
        default=True,
        help_text=_("Workload allocation approval status by department coordinator.")
    )
    assigned_date = models.DateField(auto_now_add=True)

    class Meta:
        ordering = ['-course_offering__academic_year__start_date', 'faculty__user__first_name']
        unique_together = ('faculty', 'course_offering', 'role')
        verbose_name = _("Faculty Course Assignment")
        verbose_name_plural = _("Faculty Course Assignments")

    def __str__(self):
        return f"{self.faculty.full_name} &rarr; {self.course_offering} ({self.get_role_display()})"
