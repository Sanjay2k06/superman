from django.urls import path
from . import admin_views, views

urlpatterns = [
    path("setup-options/", views.setup_options, name="setup_options"),
    path("setup-preferences/", views.setup_preferences, name="setup_preferences"),
    path("usage/me/", views.my_usage_summary, name="my_usage_summary"),
    path("resources/", views.platform_resources_list, name="platform_resources_list"),

    # Admin-only endpoints
    path("admin/groq-test/", views.admin_groq_connection_test, name="admin_groq_connection_test"),
    path("admin/companies/", admin_views.admin_companies, name="admin_companies"),
    path("admin/companies/<int:pk>/", admin_views.admin_company_detail, name="admin_company_detail"),
    path("admin/roles/", admin_views.admin_roles, name="admin_roles"),
    path("admin/roles/<int:pk>/", admin_views.admin_role_detail, name="admin_role_detail"),
    path("admin/questions/", admin_views.admin_questions, name="admin_questions"),
    path("admin/questions/bulk-upload/", admin_views.admin_questions_bulk_upload, name="admin_questions_bulk_upload"),
    path("admin/questions/<int:pk>/", admin_views.admin_question_detail, name="admin_question_detail"),
    path("admin/interview-questions/", admin_views.admin_interview_questions, name="admin_interview_questions"),
    path("admin/interview-questions/<int:pk>/", admin_views.admin_interview_question_detail, name="admin_interview_question_detail"),
    path("admin/coding-problems/", admin_views.admin_coding_problems, name="admin_coding_problems"),
    path("admin/coding-problems/<int:pk>/", admin_views.admin_coding_problem_detail, name="admin_coding_problem_detail"),
    path("admin/question-bank-summary/", admin_views.admin_question_bank_summary, name="admin_question_bank_summary"),
    path("admin/test-templates/", admin_views.admin_test_templates, name="admin_test_templates"),
    path("admin/test-templates/<int:pk>/", admin_views.admin_test_template_detail, name="admin_test_template_detail"),
    path("admin/ai-config/", admin_views.admin_ai_config, name="admin_ai_config"),
    path("admin/subscriptions/", admin_views.admin_subscriptions, name="admin_subscriptions"),
    path("admin/subscriptions/<int:pk>/", admin_views.admin_subscription_detail, name="admin_subscription_detail"),
    path("admin/rag-monitoring/", admin_views.admin_rag_monitoring, name="admin_rag_monitoring"),
    path("admin/rag-documents/", admin_views.admin_rag_upload_document, name="admin_rag_upload_document"),
    path("admin/rag-documents/<int:pk>/", admin_views.admin_rag_delete_document, name="admin_rag_delete_document"),
    path("admin/analytics/", admin_views.admin_analytics, name="admin_analytics"),
    path("admin/users/", admin_views.admin_users_directory, name="admin_users_directory"),
    path("admin/users/<int:user_id>/", admin_views.admin_user_detail, name="admin_user_detail"),
    path("admin/resumes/<int:resume_id>/download/", admin_views.admin_download_user_resume, name="admin_download_user_resume"),
    path("admin/test-attempts/<int:attempt_id>/", admin_views.admin_test_attempt_detail, name="admin_test_attempt_detail"),
    path("admin/flagged-interviews/", admin_views.admin_flagged_interviews, name="admin_flagged_interviews"),
    path("admin/interviews/<int:interview_id>/flag/", admin_views.admin_flag_interview, name="admin_flag_interview"),
]
