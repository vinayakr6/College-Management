"""
Service for computing NBA Evidence Readiness across all 10 Criteria.
Tracks checklist completion, verifies mandatory evidence artifacts,
and produces actionable readiness meters and deficiency reports.
"""

from decimal import Decimal
from apps.nba.models import NBACriterion, EvidenceReadinessItem, ReadinessStatus


def compute_cycle_readiness(cycle):
    """
    Computes comprehensive evidence readiness metrics across all 10 criteria
    for a specified NBACycle.
    Returns:
        overall_stats (dict): Total items, verified count, score, percentage, color status
        criteria_breakdown (list): Detailed stats per criterion
    """
    criteria = NBACriterion.objects.filter(tier=cycle.tier).order_by('criterion_number')

    criteria_breakdown = []
    total_all_items = 0
    total_verified_items = 0
    total_missing_items = 0
    total_in_progress_items = 0

    for crit in criteria:
        items = EvidenceReadinessItem.objects.filter(
            cycle=cycle,
            sub_criterion__criterion=crit
        )
        total_items = items.count()
        verified_items = items.filter(status=ReadinessStatus.VERIFIED).count()
        submitted_items = items.filter(status=ReadinessStatus.SUBMITTED).count()
        in_prog_items = items.filter(status=ReadinessStatus.IN_PROGRESS).count()
        missing_items = items.filter(status=ReadinessStatus.MISSING).count()
        revision_items = items.filter(status=ReadinessStatus.REVISION_REQUESTED).count()

        if total_items > 0:
            pct = round((verified_items / total_items) * 100.0, 1)
        else:
            pct = 0.0

        if pct >= 80.0:
            badge_class = 'badge-success'
            bar_color = '#16a34a'
        elif pct >= 50.0:
            badge_class = 'badge-warning'
            bar_color = '#d97706'
        else:
            badge_class = 'badge-danger'
            bar_color = '#dc2626'

        criteria_breakdown.append({
            'criterion': crit,
            'criterion_number': crit.criterion_number,
            'title': crit.title,
            'max_marks': crit.max_marks,
            'total_items': total_items,
            'verified_items': verified_items,
            'submitted_items': submitted_items,
            'in_progress_items': in_prog_items,
            'missing_items': missing_items,
            'revision_items': revision_items,
            'readiness_pct': pct,
            'badge_class': badge_class,
            'bar_color': bar_color,
        })

        total_all_items += total_items
        total_verified_items += verified_items
        total_missing_items += missing_items
        total_in_progress_items += in_prog_items

    if total_all_items > 0:
        overall_pct = round((total_verified_items / total_all_items) * 100.0, 1)
    else:
        overall_pct = 0.0

    if overall_pct >= 80.0:
        overall_status = 'STRONG_READINESS'
        overall_color = '#16a34a'
    elif overall_pct >= 50.0:
        overall_status = 'MODERATE_READINESS'
        overall_color = '#d97706'
    else:
        overall_status = 'CRITICAL_GAPS'
        overall_color = '#dc2626'

    overall_stats = {
        'total_items': total_all_items,
        'verified_items': total_verified_items,
        'missing_items': total_missing_items,
        'in_progress_items': total_in_progress_items,
        'overall_pct': overall_pct,
        'overall_status': overall_status,
        'overall_color': overall_color,
    }

    return overall_stats, criteria_breakdown
