from apps.accounts.module_access import get_sidebar_sections, get_user_accessible_modules


def navigation_context(request):
    """
    Injects role-filtered & admin-configured left-sidebar sections and
    accessible module keys into all templates.
    """
    user = getattr(request, 'user', None)
    if user and user.is_authenticated:
        accessible = get_user_accessible_modules(user)
        sections = get_sidebar_sections(user, current_path=request.path)
        return {
            'sidebar_sections': sections,
            'accessible_modules': accessible,
        }
    return {
        'sidebar_sections': [],
        'accessible_modules': set(),
    }
