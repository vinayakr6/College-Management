from django.urls import path
from . import views

app_name = 'examinations'

urlpatterns = [
    # Sessions
    path('sessions/', views.ExaminationSessionListView.as_view(), name='session_list'),
    path('sessions/add/', views.ExaminationSessionCreateView.as_view(), name='session_add'),
    path('sessions/<int:pk>/edit/', views.ExaminationSessionUpdateView.as_view(), name='session_edit'),

    # Hall Ticket & SEE Eligibility Roster
    path('eligibility/', views.SEEEligibilityRosterView.as_view(), name='eligibility_roster'),

    # Marks Entry
    path('session/<int:session_id>/offering/<int:offering_id>/marks/', views.EnterSEEMarksView.as_view(), name='enter_see_marks'),

    # Moderation
    path('result/<int:result_id>/moderation/', views.ModerationReviewView.as_view(), name='moderation_review'),

    # Publication
    path('session/<int:session_id>/publish/', views.PublishResultsView.as_view(), name='publish_results'),

    # Student Grade Card
    path('grade-card/', views.StudentGradeCardView.as_view(), name='student_grade_card'),

    # Institutional Marks Ledger & Result Gazette
    path('ledger/', views.MarksLedgerReportView.as_view(), name='marks_ledger'),

    # Grading Policies
    path('policies/', views.GradingPolicyListView.as_view(), name='policy_list'),
    path('policies/add/', views.GradingPolicyCreateView.as_view(), name='policy_add'),
    path('policies/<int:pk>/edit/', views.GradingPolicyUpdateView.as_view(), name='policy_edit'),
]
