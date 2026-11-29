from django.urls import path
from . import views

urlpatterns = [
    path("upload/", views.upload_resume, name="upload_resume"),
    path("manual/", views.create_manual_resume, name="create_manual_resume"),
    path("parse-jd-file/", views.parse_jd_file_view, name="parse_jd_file"),
    path("my-resumes/", views.my_resumes, name="my_resumes"),
    path("latest/", views.latest_resume, name="latest_resume"),
    path("<int:resume_id>/", views.resume_detail, name="resume_detail"),
    path("<int:resume_id>/confirm/", views.confirm_resume, name="confirm_resume"),
    path("<int:resume_id>/analyze/", views.analyze_resume_ats, name="analyze_resume_ats"),
    path("<int:resume_id>/compare-jd/", views.compare_resume_jd, name="compare_resume_jd"),
    path("<int:resume_id>/reindex/", views.reindex_resume_rag, name="reindex_resume_rag"),
    path("<int:resume_id>/rag-preview/", views.preview_resume_rag, name="preview_resume_rag"),
    path("<int:resume_id>/replace/", views.replace_resume, name="replace_resume"),
    path("<int:resume_id>/download/", views.download_resume, name="download_resume"),
]
