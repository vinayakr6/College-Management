"""
Aggregation & CSV export service for Research, Innovation, Patents & Student Projects.
All metrics strictly represent persisted database records with zero fabrication.
"""

import csv
from decimal import Decimal
from django.db.models import Avg, Sum
from django.http import HttpResponse

from apps.institution.models import OutcomeFrameworkType
from apps.research.models import (
    GrantStatus, PatentRecord, PatentStatus, ProjectStatus,
    PublicationStatus, PublicationType, ResearchGrantConsultancy,
    ResearchPublication, StudentProject
)


def compile_research_summary(academic_year=None, department=None):
    """
    Aggregates verified research, grant, patent, and student project metrics.
    """
    pubs = ResearchPublication.objects.all()
    grants = ResearchGrantConsultancy.objects.all()
    patents = PatentRecord.objects.all()
    projects = StudentProject.objects.all()

    if academic_year:
        pubs = pubs.filter(academic_year=academic_year)
        grants = grants.filter(academic_year=academic_year)
        patents = patents.filter(academic_year=academic_year)
        projects = projects.filter(academic_year=academic_year)
    if department:
        pubs = pubs.filter(department=department)
        grants = grants.filter(department=department)
        patents = patents.filter(department=department)
        projects = projects.filter(program__department=department)

    pubs_verified = pubs.filter(status=PublicationStatus.VERIFIED).count()
    total_citations = pubs.aggregate(total=Sum('citation_count'))['total'] or 0

    pub_breakdown = []
    for code, label in PublicationType.choices:
        cnt = pubs.filter(publication_type=code).count()
        if cnt > 0:
            pub_breakdown.append({'code': str(code), 'label': str(label), 'count': cnt})

    total_sanctioned = grants.aggregate(total=Sum('sanctioned_amount_inr'))['total'] or Decimal('0.00')
    total_received = grants.aggregate(total=Sum('amount_received_inr'))['total'] or Decimal('0.00')

    patents_granted = patents.filter(status=PatentStatus.GRANTED).count()
    patents_published = patents.filter(status=PatentStatus.PUBLISHED).count()

    projects_evaluated = projects.filter(status__in=[ProjectStatus.EVALUATED, ProjectStatus.COMPLETED]).count()
    avg_project_score = projects.filter(evaluation_score__isnull=False).aggregate(avg=Avg('evaluation_score'))['avg']
    projects_11_po = projects.filter(scheme__outcome_framework=OutcomeFrameworkType.FRAMEWORK_11_PO).count()
    projects_12_po = projects.filter(scheme__outcome_framework=OutcomeFrameworkType.FRAMEWORK_12_PO).count()

    warnings = []
    unverified_pubs = pubs.filter(status=PublicationStatus.PUBLISHED).count()
    if unverified_pubs > 0:
        warnings.append(f"{unverified_pubs} published paper(s) await NBA Criterion 5 verification.")
    pending_eval_projects = projects.filter(status__in=[ProjectStatus.PROPOSED, ProjectStatus.IN_PROGRESS]).count()
    if pending_eval_projects > 0:
        warnings.append(f"{pending_eval_projects} student project(s) have not yet completed final evaluation.")

    return {
        'publications_total': pubs.count(),
        'publications_verified': pubs_verified,
        'total_citations': total_citations,
        'pub_breakdown': pub_breakdown,
        'grants_total': grants.count(),
        'grants_completed': grants.filter(status=GrantStatus.COMPLETED).count(),
        'total_sanctioned_inr': total_sanctioned,
        'total_received_inr': total_received,
        'patents_total': patents.count(),
        'patents_published': patents_published,
        'patents_granted': patents_granted,
        'projects_total': projects.count(),
        'projects_evaluated': projects_evaluated,
        'avg_project_score': round(float(avg_project_score), 2) if avg_project_score is not None else None,
        'projects_11_po': projects_11_po,
        'projects_12_po': projects_12_po,
        'warnings': warnings,
    }


def export_publications_csv(queryset):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="research_publications.csv"'
    writer = csv.writer(response)
    writer.writerow([
        'Title', 'Type', 'Journal / Conference', 'ISSN/ISBN', 'DOI/URL',
        'Academic Year', 'Department', 'Lead Author', 'Co-Authors',
        'Publication Date', 'Indexing', 'Citations', 'Status'
    ])
    for p in queryset.select_related('academic_year', 'department', 'lead_author'):
        writer.writerow([
            p.title,
            p.get_publication_type_display(),
            p.journal_or_conference_name,
            p.issn_isbn,
            p.doi_or_url,
            p.academic_year.name,
            p.department.code,
            p.lead_author.get_full_name() or p.lead_author.username,
            p.co_authors_text,
            p.publication_date.isoformat() if p.publication_date else '',
            p.indexing,
            p.citation_count,
            p.get_status_display(),
        ])
    return response


def export_grants_csv(queryset):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="research_grants_consultancy.csv"'
    writer = csv.writer(response)
    writer.writerow([
        'Project Code', 'Title', 'Type', 'Funding Agency', 'Academic Year',
        'Department', 'Principal Investigator', 'Sanctioned (INR)',
        'Received (INR)', 'Start Date', 'End Date', 'Status'
    ])
    for g in queryset.select_related('academic_year', 'department', 'principal_investigator'):
        writer.writerow([
            g.project_code,
            g.title,
            g.get_engagement_type_display(),
            g.funding_agency,
            g.academic_year.name,
            g.department.code,
            g.principal_investigator.get_full_name() or g.principal_investigator.username,
            str(g.sanctioned_amount_inr),
            str(g.amount_received_inr),
            g.start_date.isoformat(),
            g.end_date.isoformat() if g.end_date else '',
            g.get_status_display(),
        ])
    return response


def export_projects_csv(queryset):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="student_projects.csv"'
    writer = csv.writer(response)
    writer.writerow([
        'Project Code', 'Title', 'Category', 'Academic Year', 'Program',
        'VTU Scheme', 'PO Framework', 'Guide', 'Domain', 'Target POs',
        'Status', 'Evaluation Score'
    ])
    for pr in queryset.select_related('academic_year', 'program', 'scheme', 'guide'):
        writer.writerow([
            pr.project_code,
            pr.title,
            pr.get_category_display(),
            pr.academic_year.name,
            pr.program.code,
            pr.scheme.name,
            pr.scheme.get_outcome_framework_display(),
            pr.guide.get_full_name() or pr.guide.username,
            pr.domain_area,
            pr.target_po_codes,
            pr.get_status_display(),
            str(pr.evaluation_score) if pr.evaluation_score is not None else '',
        ])
    return response
