"""
Analytics & CSV export service for Training, Internships & Placements.
Metrics are derived strictly from persisted database rows with zero fabrication.
"""

import csv
from django.db.models import Avg, Max
from django.http import HttpResponse

from apps.placements.models import (
    ApplicationStatus, DriveStatus, DriveType, InternshipStatus,
    PlacementApplication, PlacementDrive, RecruitingPartner,
    StudentInternship, TrainingProgram
)


def compile_placement_summary(academic_year=None, program=None):
    """
    Aggregates verified placement, internship, and training statistics
    suitable for NBA Criterion 4 reporting.
    """
    drives = PlacementDrive.objects.exclude(status=DriveStatus.CANCELLED)
    apps = PlacementApplication.objects.all()
    internships = StudentInternship.objects.all()
    trainings = TrainingProgram.objects.all()

    if academic_year:
        drives = drives.filter(academic_year=academic_year)
        apps = apps.filter(drive__academic_year=academic_year)
        internships = internships.filter(academic_year=academic_year)
        trainings = trainings.filter(academic_year=academic_year)
    if program:
        apps = apps.filter(student__program=program)
        internships = internships.filter(student__program=program)

    offers = apps.filter(status__in=[ApplicationStatus.OFFERED, ApplicationStatus.ACCEPTED])
    full_time_offers = offers.filter(drive__drive_type__in=[DriveType.FULL_TIME, DriveType.INTERNSHIP_PPO])
    unique_students_placed = full_time_offers.values('student_id').distinct().count()
    verified_offers_count = offers.filter(verified_by__isnull=False).count()

    ctc_stats = full_time_offers.filter(offered_ctc_lpa__isnull=False).aggregate(
        avg_ctc=Avg('offered_ctc_lpa'),
        max_ctc=Max('offered_ctc_lpa')
    )

    internships_evaluated = internships.filter(status=InternshipStatus.EVALUATED).count()
    internships_completed_pending = internships.filter(status=InternshipStatus.COMPLETED).count()

    warnings = []
    unverified_offers = offers.filter(verified_by__isnull=True).count()
    if unverified_offers > 0:
        warnings.append(f"{unverified_offers} placement offer(s) lack Coordinator/HOD verification for NBA Criterion 4.")
    if internships_completed_pending > 0:
        warnings.append(f"{internships_completed_pending} completed student internship(s) await faculty evaluation.")

    return {
        'partners_active': RecruitingPartner.objects.filter(is_active=True).count(),
        'drives_total': drives.count(),
        'applications_total': apps.count(),
        'offers_total': offers.count(),
        'verified_offers_count': verified_offers_count,
        'unique_students_placed': unique_students_placed,
        'avg_ctc_lpa': round(float(ctc_stats['avg_ctc']), 2) if ctc_stats['avg_ctc'] is not None else None,
        'max_ctc_lpa': round(float(ctc_stats['max_ctc']), 2) if ctc_stats['max_ctc'] is not None else None,
        'internships_total': internships.count(),
        'internships_evaluated': internships_evaluated,
        'trainings_total': trainings.count(),
        'warnings': warnings,
    }


def export_offers_csv(queryset):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="placement_applications_offers.csv"'
    writer = csv.writer(response)
    writer.writerow([
        'Drive Code', 'Company', 'Drive Type', 'Role', 'Student USN',
        'Student Name', 'Program', 'Scheme', 'Reported CGPA',
        'Status', 'Offered CTC (LPA)', 'Offer Letter Ref', 'Verified By'
    ])
    for app in queryset.select_related(
        'drive__company', 'student__user', 'student__program',
        'student__cohort__regulation_scheme', 'verified_by'
    ):
        writer.writerow([
            app.drive.drive_code,
            app.drive.company.name,
            app.drive.get_drive_type_display(),
            app.drive.job_role,
            app.student.usn,
            app.student.full_name,
            app.student.program.code,
            app.student.cohort.regulation_scheme.name,
            str(app.reported_cgpa),
            app.get_status_display(),
            str(app.offered_ctc_lpa) if app.offered_ctc_lpa is not None else '',
            app.offer_letter_ref,
            app.verified_by.username if app.verified_by else 'Unverified',
        ])
    return response


def export_internships_csv(queryset):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="student_internships.csv"'
    writer = csv.writer(response)
    writer.writerow([
        'USN', 'Student Name', 'Program', 'Academic Year',
        'Organization', 'Domain', 'Start Date', 'End Date',
        'Weeks', 'Stipend (INR)', 'Faculty Mentor', 'Status', 'Evaluation Score'
    ])
    for it in queryset.select_related('student__user', 'student__program', 'academic_year', 'faculty_mentor'):
        writer.writerow([
            it.student.usn,
            it.student.full_name,
            it.student.program.code,
            it.academic_year.name,
            it.organization_name,
            it.domain,
            it.start_date.isoformat(),
            it.end_date.isoformat(),
            it.duration_weeks,
            str(it.stipend_inr),
            it.faculty_mentor.get_full_name() or it.faculty_mentor.username if it.faculty_mentor else '-',
            it.get_status_display(),
            str(it.evaluation_score) if it.evaluation_score is not None else '',
        ])
    return response
