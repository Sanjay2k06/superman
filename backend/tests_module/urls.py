from django.urls import path
from . import views

urlpatterns = [
    path("categories/", views.categories, name="test_categories"),
    path("aptitude-banks/", views.aptitude_bank_overview, name="aptitude_bank_overview"),
    path("questions/<str:category_name>/", views.questions_by_category, name="questions_by_category"),
    path("start/", views.start_timed_test, name="start_timed_test"),
    path("submit/", views.submit_test, name="submit_test"),
    path("my-attempts/", views.my_attempts, name="my_attempts"),
    path("attempt/<int:attempt_id>/autosave/", views.autosave_attempt, name="autosave_attempt"),
    path("attempt/<int:attempt_id>/submit/", views.submit_timed_attempt, name="submit_timed_attempt"),
    path("attempt/<int:attempt_id>/", views.attempt_detail, name="attempt_detail"),
]
