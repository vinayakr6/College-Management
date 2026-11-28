"""
URL configuration for College ERP project.
"""

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('apps.accounts.urls', namespace='accounts')),
    path('institution/', include('apps.institution.urls', namespace='institution')),
    path('academics/', include('apps.academics.urls', namespace='academics')),
    path('faculty/', include('apps.faculty.urls', namespace='faculty')),
    path('students/', include('apps.students.urls', namespace='students')),
    path('timetable/', include('apps.timetable.urls', namespace='timetable')),
    path('attendance/', include('apps.attendance.urls', namespace='attendance')),
    path('assessment/', include('apps.assessment.urls', namespace='assessment')),
    path('examinations/', include('apps.examinations.urls', namespace='examinations')),
    path('obe/', include('apps.obe.urls', namespace='obe')),
    path('historical-import/', include('apps.historical_import.urls', namespace='historical_import')),
    path('nba/', include('apps.nba.urls', namespace='nba')),
    path('iqac/', include('apps.iqac.urls', namespace='iqac')),
    path('research/', include('apps.research.urls', namespace='research')),
    path('placements/', include('apps.placements.urls', namespace='placements')),
    path('library/', include('apps.library.urls', namespace='library')),
    path('notifications/', include('apps.notifications.urls', namespace='notifications')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
