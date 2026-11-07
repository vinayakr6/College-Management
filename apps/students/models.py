"""
Models for student information, admission details, and course enrollments.
Strictly preserves the student's original admission cohort and governing VTU scheme.
"""

from django.db import models
from django.contrib.auth.models import User
from django.utils.translation import gettext_lazy as _
from apps.institution.models import Program, Cohort, Section
from apps.academics.models import CourseOffering


class AdmissionQuota(models.TextChoices):
    CET = 'CET', _('KEA / CET (Government Quota)')
    COMEDK = 'COMEDK', _('COMED-K Quota')
    MANAGEMENT = 'MGT', _('Management Quota')
    SNQ = 'SNQ', _('Supernumerary Quota (SNQ)')
    LATERAL = 'LATERAL', _('Lateral Entry (Diploma)')
    GOI = 'GOI', _('Government of India Nominee')


class EnrollmentStatus(models.TextChoices):
    ACTIVE = 'ACTIVE', _('Active Enrolled')
    GRADUATED = 'GRADUATED', _('Graduated / Degree Awarded')
    DETAINED = 'DETAINED', _('Detained (Attendance / CIE)')
    DISCONTINUED = 'DISCONTINUED', _('Discontinued')
    TRANSFERRED = 'TRANSFERRED', _('College Transfer')


class StudentProfile(models.Model):
    """
    Student academic record permanently linked to their admission cohort and scheme.
    """
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='student_profile'
    )
    usn = models.CharField(
        max_length=20,
        unique=True,
        db_index=True,
        help_text=_("VTU University Seat Number, e.g. 1VA22CS045")
    )
    program = models.ForeignKey(
        Program,
        on_delete=models.PROTECT,
        related_name='students'
    )
    cohort = models.ForeignKey(
        Cohort,
        on_delete=models.PROTECT,
        related_name='students',
        help_text=_("Permanent admission cohort. Links this student to their governing 11-PO or 12-PO scheme.")
    )
    current_section = models.ForeignKey(
        Section,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='students',
        help_text=_("Current classroom section assignment.")
    )
    admission_quota = models.CharField(
        max_length=10,
        choices=AdmissionQuota.choices,
        default=AdmissionQuota.CET
    )
    admission_date = models.DateField()
    enrollment_status = models.CharField(
        max_length=15,
        choices=EnrollmentStatus.choices,
        default=EnrollmentStatus.ACTIVE
    )
    parent_name = models.CharField(max_length=150, blank=True)
    parent_phone = models.CharField(max_length=25, blank=True)
    blood_group = models.CharField(max_length=10, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['usn']
        verbose_name = _("Student Profile")
        verbose_name_plural = _("Student Profiles")

    def __str__(self):
        name = self.user.get_full_name() or self.user.username
        return f"{self.usn} - {name} ({self.cohort.name})"

    @property
    def full_name(self):
        return self.user.get_full_name() or self.user.username

    @property
    def email(self):
        return self.user.email

    @property
    def regulation_scheme(self):
        return self.cohort.regulation_scheme

    @property
    def outcome_framework(self):
        return self.cohort.outcome_framework

    @property
    def po_count(self):
        return self.cohort.po_count


class EnrollmentType(models.TextChoices):
    REGULAR = 'REGULAR', _('Regular Credit Enrollment')
    AUDIT = 'AUDIT', _('Audit Course (Non-Credit)')
    RE_REGISTRATION = 'REREG', _('Re-Registration (Backlog / Fast-track)')


class StudentCourseEnrollment(models.Model):
    """
    Enrollment of a student in a specific CourseOffering.
    """
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name='course_enrollments'
    )
    course_offering = models.ForeignKey(
        CourseOffering,
        on_delete=models.CASCADE,
        related_name='student_enrollments'
    )
    enrollment_type = models.CharField(
        max_length=10,
        choices=EnrollmentType.choices,
        default=EnrollmentType.REGULAR
    )
    enrolled_date = models.DateField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['course_offering__course__code', 'student__usn']
        unique_together = ('student', 'course_offering')
        verbose_name = _("Student Course Enrollment")
        verbose_name_plural = _("Student Course Enrollments")

    def __str__(self):
        return f"{self.student.usn} in {self.course_offering.course.code}"
