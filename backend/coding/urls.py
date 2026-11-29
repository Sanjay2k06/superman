from django.urls import path
from . import views

urlpatterns = [
    path("levels/", views.coding_levels_summary, name="coding_levels_summary"),
    path("problems/", views.list_problems, name="coding_problems"),
    path("problems/<int:problem_id>/", views.problem_detail, name="coding_problem_detail"),
    path("problems/<int:problem_id>/reveal-hint/", views.reveal_problem_hint, name="reveal_problem_hint"),
    path("problems/<int:problem_id>/draft/", views.save_problem_draft, name="save_problem_draft"),
    path("sessions/start/", views.start_coding_session, name="start_coding_session"),
    path("sessions/<int:session_id>/", views.coding_session_detail, name="coding_session_detail"),
    path("sessions/<int:session_id>/complete/", views.complete_coding_session, name="complete_coding_session"),
    path("run/", views.run_sample_tests, name="run_sample_tests"),
    path("submit/", views.submit_solution, name="submit_solution"),
    path("submissions/", views.my_submissions, name="my_coding_submissions"),
]
