from django import template

register = template.Library()


@register.filter(name='dict_get')
def dict_get(dictionary, key):
    """Safely retrieves key from a dictionary in Django templates."""
    if isinstance(dictionary, dict):
        return dictionary.get(key, '-')
    return '-'


@register.filter(name='co_attainment_badge')
def co_attainment_badge(status):
    """Returns CSS badge class for calculation or attainment status."""
    st = str(status).upper()
    if 'APPROVED' in st or 'FROZEN' in st or st == 'VERIFIED':
        return 'badge-success'
    elif 'CALCULATED' in st or 'SUBMITTED' in st:
        return 'badge-info'
    elif 'REVIEW' in st or 'IN_PROGRESS' in st:
        return 'badge-warning'
    elif 'MISSING' in st or 'NOT_CALCULATED' in st or 'REVISION' in st:
        return 'badge-danger'
    return 'badge-neutral'


@register.filter(name='format_score')
def format_score(val):
    """Formats float/Decimal to 2 decimal places, or dash if missing."""
    if val is None or val == '-' or val == '':
        return '-'
    try:
        return f"{float(val):.2f}"
    except (ValueError, TypeError):
        return str(val)
