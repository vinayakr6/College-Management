from django.urls import path
from . import views

app_name = 'timetable'

urlpatterns = [
    # Academic Calendar
    path('calendar/', views.AcademicCalendarListView.as_view(), name='calendar_list'),
    path('calendar/add/', views.AcademicCalendarCreateView.as_view(), name='calendar_add'),
    path('calendar/<int:pk>/edit/', views.AcademicCalendarUpdateView.as_view(), name='calendar_edit'),
    path('calendar/<int:pk>/delete/', views.AcademicCalendarDeleteView.as_view(), name='calendar_delete'),

    # Timetable Matrix Grid
    path('', views.TimetableGridView.as_view(), name='grid'),
    path('entry/add/', views.TimetableEntryCreateView.as_view(), name='entry_add'),
    path('entry/<int:pk>/edit/', views.TimetableEntryUpdateView.as_view(), name='entry_edit'),
    path('entry/<int:pk>/delete/', views.TimetableEntryDeleteView.as_view(), name='entry_delete'),

    # API
    path('api/check-conflict/', views.TimetableConflictCheckAPIView.as_view(), name='check_conflict'),
]
