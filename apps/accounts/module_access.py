"""
Central Registry and Evaluation Engine for Admin-Controlled Module Access.
Controls both left-sidebar navigation visibility and server-side middleware enforcement.
"""

from django.urls import reverse, NoReverseMatch
from apps.accounts.models import Role


ERP_MODULES = [
    # Overview
    {
        'key': 'dashboard',
        'label': 'Dashboard',
        'icon': '🏠',
        'section': 'Overview',
        'url_name': 'accounts:dashboard',
        'prefixes': [],  # Home root '/' always checked cleanly
    },
    {
        'key': 'notifications',
        'label': 'Inbox & Notices',
        'icon': '🔔',
        'section': 'Overview',
        'url_name': 'notifications:inbox',
        'prefixes': ['/notifications/'],
    },

    # Academics & Classes
    {
        'key': 'institution',
        'label': 'Depts & Schemes',
        'icon': '🏛️',
        'section': 'Academics',
        'url_name': 'institution:scheme_list',
        'prefixes': ['/institution/'],
    },
    {
        'key': 'academics',
        'label': 'Courses',
        'icon': '📘',
        'section': 'Academics',
        'url_name': 'academics:course_list',
        'prefixes': ['/academics/'],
    },
    {
        'key': 'timetable',
        'label': 'Timetable & Cal',
        'icon': '🗓️',
        'section': 'Academics',
        'url_name': 'timetable:grid',
        'prefixes': ['/timetable/'],
    },
    {
        'key': 'attendance',
        'label': 'Attendance',
        'student_label': 'My Attendance',
        'icon': '✅',
        'section': 'Academics',
        'url_name': 'attendance:dashboard',
        'student_url_name': 'attendance:student_attendance',
        'prefixes': ['/attendance/'],
    },

    # Exams & OBE
    {
        'key': 'assessment',
        'label': 'CIE & Marks',
        'student_label': 'My CIE Marks',
        'icon': '📝',
        'section': 'Exams & OBE',
        'url_name': 'assessment:workspace',
        'student_url_name': 'assessment:student_cie',
        'prefixes': ['/assessment/'],
    },
    {
        'key': 'examinations',
        'label': 'Examinations',
        'student_label': 'My Grade Card',
        'icon': '🎓',
        'section': 'Exams & OBE',
        'url_name': 'examinations:session_list',
        'student_url_name': 'examinations:student_grade_card',
        'prefixes': ['/examinations/'],
    },
    {
        'key': 'obe',
        'label': 'OBE Outcomes',
        'icon': '🎯',
        'section': 'Exams & OBE',
        'url_name': 'obe:dashboard',
        'prefixes': ['/obe/'],
    },
    {
        'key': 'nba',
        'label': 'NBA & SAR',
        'icon': '🏅',
        'section': 'Exams & OBE',
        'url_name': 'nba:dashboard',
        'prefixes': ['/nba/'],
    },

    # Quality, R&D & Campus Life
    {
        'key': 'iqac',
        'label': 'IQAC & Events',
        'student_label': 'Workshops & Events',
        'icon': '📋',
        'section': 'Quality & Campus',
        'url_name': 'iqac:dashboard',
        'student_url_name': 'iqac:event_list',
        'prefixes': ['/iqac/'],
    },
    {
        'key': 'research',
        'label': 'Research & Projects',
        'student_label': 'Student Projects',
        'icon': '🔬',
        'section': 'Quality & Campus',
        'url_name': 'research:dashboard',
        'student_url_name': 'research:project_list',
        'prefixes': ['/research/'],
    },
    {
        'key': 'placements',
        'label': 'Placements',
        'student_label': 'Drives & Internships',
        'icon': '💼',
        'section': 'Quality & Campus',
        'url_name': 'placements:dashboard',
        'student_url_name': 'placements:drive_list',
        'prefixes': ['/placements/'],
    },
    {
        'key': 'library',
        'label': 'Library & Labs',
        'student_label': 'Library',
        'icon': '📚',
        'section': 'Quality & Campus',
        'url_name': 'library:dashboard',
        'student_url_name': 'library:catalogue_list',
        'prefixes': ['/library/'],
    },

    # People & Administration
    {
        'key': 'faculty',
        'label': 'Faculty',
        'icon': '👩‍🏫',
        'section': 'Administration',
        'url_name': 'faculty:faculty_list',
        'prefixes': ['/faculty/'],
    },
    {
        'key': 'students',
        'label': 'Students',
        'icon': '🧑‍🎓',
        'section': 'Administration',
        'url_name': 'students:student_list',
        'prefixes': ['/students/'],
    },
    {
        'key': 'historical_import',
        'label': 'Historical Import',
        'icon': '📥',
        'section': 'Administration',
        'url_name': 'historical_import:batch_list',
        'prefixes': ['/historical-import/'],
    },
    {
        'key': 'user_admin',
        'label': 'Users & Access',
        'icon': '🛡️',
        'section': 'Administration',
        'url_name': 'accounts:user_list',
        'prefixes': ['/users/', '/access-control/'],
    },
    {
        'key': 'audit_log',
        'label': 'Audit Trail',
        'icon': '📜',
        'section': 'Administration',
        'url_name': 'accounts:audit_log',
        'prefixes': ['/audit-log/'],
    },
]

MODULE_CHOICES = [(m['key'], f"{m['section']}: {m['label']}") for m in ERP_MODULES]
MODULE_DICT = {m['key']: m for m in ERP_MODULES}
ALL_MODULE_KEYS = [m['key'] for m in ERP_MODULES]

DEFAULT_ROLE_MODULES = {
    Role.SUPER_ADMIN: set(ALL_MODULE_KEYS),
    Role.PRINCIPAL: {
        'dashboard', 'notifications', 'institution', 'academics', 'timetable',
        'attendance', 'assessment', 'examinations', 'obe', 'nba', 'iqac',
        'research', 'placements', 'library', 'historical_import',
        'faculty', 'students', 'user_admin',
    },
    Role.HOD: {
        'dashboard', 'notifications', 'institution', 'academics', 'timetable',
        'attendance', 'assessment', 'examinations', 'obe', 'nba', 'iqac',
        'research', 'placements', 'library', 'historical_import',
        'faculty', 'students',
    },
    Role.FACULTY: {
        'dashboard', 'notifications', 'institution', 'academics', 'timetable',
        'attendance', 'assessment', 'examinations', 'obe', 'nba', 'iqac',
        'research', 'placements', 'library', 'faculty', 'students',
    },
    Role.EXAM_CELL: {
        'dashboard', 'notifications', 'institution', 'academics', 'attendance',
        'examinations', 'iqac', 'research', 'placements', 'library',
        'historical_import', 'students',
    },
    Role.IQAC_NBA: {
        'dashboard', 'notifications', 'institution', 'academics', 'attendance',
        'assessment', 'examinations', 'obe', 'nba', 'iqac', 'research',
        'placements', 'library', 'historical_import', 'faculty', 'students',
    },
    Role.AUDITOR: {
        'dashboard', 'notifications', 'institution', 'academics', 'examinations',
        'obe', 'nba', 'iqac', 'research', 'placements', 'library',
        'historical_import', 'faculty', 'students', 'audit_log',
    },
    Role.STUDENT: {
        'dashboard', 'notifications', 'timetable', 'attendance', 'assessment',
        'examinations', 'iqac', 'research', 'placements', 'library',
    },
}


def get_role_effective_modules(role_code):
    """
    Returns set of enabled module keys for a role, combining DEFAULT_ROLE_MODULES
    with any admin-saved RoleModuleAccess overrides from the database.
    """
    from apps.accounts.models import RoleModuleAccess
    if role_code == Role.SUPER_ADMIN:
        return set(ALL_MODULE_KEYS)

    base = set(DEFAULT_ROLE_MODULES.get(role_code, set()))
    try:
        overrides = RoleModuleAccess.objects.filter(role=role_code)
        for ov in overrides:
            if ov.is_enabled:
                base.add(ov.module_key)
            else:
                base.discard(ov.module_key)
    except Exception:
        # Table may not exist during initial migrations before accounts migrate
        pass
    return base


def get_user_accessible_modules(user):
    """
    Returns the exact set of ERP module keys accessible to `user`.
    Priority:
      1. Superuser -> All modules
      2. Explicit UserProfile.revoked_modules -> Denied
      3. Explicit UserProfile.granted_modules -> Allowed
      4. Role effective modules (RoleModuleAccess overrides + defaults)
    """
    if not user or not user.is_authenticated:
        return set()
    if user.is_superuser:
        return set(ALL_MODULE_KEYS)

    profile = getattr(user, 'profile', None)
    if not profile or not profile.is_active_in_college:
        return set()

    if profile.role == Role.SUPER_ADMIN:
        return set(ALL_MODULE_KEYS)

    effective = get_role_effective_modules(profile.role)
    granted = set(profile.granted_modules or [])
    revoked = set(profile.revoked_modules or [])

    return (effective | granted) - revoked


def user_has_module_access(user, module_key):
    return module_key in get_user_accessible_modules(user)


def resolve_module_for_path(path):
    """Maps a request path prefix to its governing ERP module key."""
    for mod in ERP_MODULES:
        for prefix in mod['prefixes']:
            if path.startswith(prefix):
                return mod['key']
    return None


def get_sidebar_sections(user, current_path=""):
    """
    Constructs grouped left-sidebar navigation sections containing ONLY
    the modules accessible to the current user.
    """
    accessible = get_user_accessible_modules(user)
    if not accessible:
        return []

    profile = getattr(user, 'profile', None)
    is_student = bool(profile and profile.role == Role.STUDENT and not user.is_superuser)

    sections_order = ['Overview', 'Academics', 'Exams & OBE', 'Quality & Campus', 'Administration']
    grouped = {sec: [] for sec in sections_order}

    for mod in ERP_MODULES:
        key = mod['key']
        if key not in accessible:
            continue

        url_name = mod.get('student_url_name') if (is_student and mod.get('student_url_name')) else mod['url_name']
        label = mod.get('student_label') if (is_student and mod.get('student_label')) else mod['label']
        try:
            url = reverse(url_name)
        except NoReverseMatch:
            continue

        if key == 'dashboard':
            is_active = current_path == '/'
        else:
            is_active = any(current_path.startswith(pfx) for pfx in mod['prefixes'])

        grouped[mod['section']].append({
            'key': key,
            'label': label,
            'icon': mod['icon'],
            'url': url,
            'is_active': is_active,
        })

    # Return only non-empty sections
    return [{'title': sec, 'items': grouped[sec]} for sec in sections_order if grouped[sec]]
