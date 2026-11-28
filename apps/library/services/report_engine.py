"""
Analytics & CSV export service for Library, Laboratories & Asset Inventory.
All metrics strictly reflect persisted database rows with zero fabrication.
"""

import csv
from decimal import Decimal
from django.db.models import Sum
from django.http import HttpResponse
from django.utils import timezone

from apps.library.models import (
    AssetCondition, AssetItem, AssetMaintenanceLog, BookCirculation,
    CirculationStatus, LabUtilizationLog, Laboratory, LibraryResource,
    MaintenanceStatus, SafetyComplianceStatus
)


def compile_library_lab_summary(department=None):
    resources = LibraryResource.objects.filter(is_active=True)
    circulations = BookCirculation.objects.all()
    labs = Laboratory.objects.filter(is_active=True)
    assets = AssetItem.objects.all()
    maintenances = AssetMaintenanceLog.objects.all()
    utilizations = LabUtilizationLog.objects.all()

    if department:
        resources = resources.filter(department=department)
        circulations = circulations.filter(resource__department=department)
        labs = labs.filter(department=department)
        assets = assets.filter(department=department)
        maintenances = maintenances.filter(asset__department=department)
        utilizations = utilizations.filter(laboratory__department=department)

    total_copies = resources.aggregate(s=Sum('total_copies'))['s'] or 0
    available_copies = resources.aggregate(s=Sum('available_copies'))['s'] or 0
    active_loans = circulations.filter(status=CirculationStatus.ISSUED)
    today = timezone.localdate()
    overdue_loans = active_loans.filter(due_date__lt=today).count()

    total_asset_qty = assets.aggregate(q=Sum('quantity'))['q'] or 0
    # Compute total asset value across quantity * purchase_cost_inr
    total_asset_value = sum((a.purchase_cost_inr * a.quantity) for a in assets) if assets.exists() else Decimal('0.00')
    assets_issue_count = assets.filter(
        condition__in=[AssetCondition.UNDER_MAINTENANCE, AssetCondition.CALIBRATION_DUE]
    ).count()
    open_maintenances = maintenances.filter(
        status__in=[MaintenanceStatus.SCHEDULED, MaintenanceStatus.IN_PROGRESS]
    ).count()
    total_lab_hours = utilizations.aggregate(h=Sum('hours_used'))['h'] or Decimal('0.0')

    labs_non_compliant = labs.exclude(safety_compliance_status=SafetyComplianceStatus.COMPLIANT).count()

    warnings = []
    if overdue_loans > 0:
        warnings.append(f"{overdue_loans} issued library book(s) are overdue beyond due date.")
    if assets_issue_count > 0:
        warnings.append(f"{assets_issue_count} laboratory/campus asset(s) require maintenance or calibration.")
    if labs_non_compliant > 0:
        warnings.append(f"{labs_non_compliant} laboratory/laboratories require safety audit review.")

    return {
        'titles_count': resources.count(),
        'total_copies': total_copies,
        'available_copies': available_copies,
        'active_loans_count': active_loans.count(),
        'overdue_loans_count': overdue_loans,
        'labs_count': labs.count(),
        'labs_compliant_count': labs.filter(safety_compliance_status=SafetyComplianceStatus.COMPLIANT).count(),
        'assets_items_count': assets.count(),
        'assets_total_qty': total_asset_qty,
        'total_asset_value_inr': total_asset_value,
        'open_maintenances_count': open_maintenances,
        'total_lab_hours': total_lab_hours,
        'warnings': warnings,
    }


def export_library_catalogue_csv(queryset):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="library_catalogue.csv"'
    writer = csv.writer(response)
    writer.writerow([
        'Accession #', 'Title', 'Authors', 'Publisher', 'ISBN/ISSN',
        'Category', 'Department', 'Shelf Location', 'Total Copies', 'Available Copies', 'Unit Cost (INR)'
    ])
    for r in queryset.select_related('department'):
        writer.writerow([
            r.accession_number,
            r.title,
            r.authors,
            r.publisher,
            r.isbn_issn,
            r.get_category_display(),
            r.department.code if r.department else 'Central Library',
            r.shelf_location,
            r.total_copies,
            r.available_copies,
            str(r.unit_cost_inr),
        ])
    return response


def export_assets_csv(queryset):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="lab_asset_inventory.csv"'
    writer = csv.writer(response)
    writer.writerow([
        'Asset Tag', 'Name', 'Category', 'Department', 'Laboratory',
        'Serial Number', 'Purchase Date', 'Unit Cost (INR)', 'Quantity', 'Condition', 'Custodian'
    ])
    for a in queryset.select_related('department', 'laboratory', 'custodian'):
        writer.writerow([
            a.asset_tag,
            a.name,
            a.get_category_display(),
            a.department.code,
            a.laboratory.lab_code if a.laboratory else 'General Dept',
            a.serial_number,
            a.purchase_date.isoformat(),
            str(a.purchase_cost_inr),
            a.quantity,
            a.get_condition_display(),
            a.custodian.username if a.custodian else '-',
        ])
    return response
