import os

from django.contrib import admin
from django.http import FileResponse, HttpResponse
from django.urls import path, reverse
from django.utils.html import format_html

from .models import Resume, ResumeParsedData


class ResumeParsedDataInline(admin.StackedInline):
    model = ResumeParsedData
    extra = 0
    can_delete = False


@admin.register(Resume)
class ResumeAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "original_filename",
        "file_type",
        "resume_score",
        "is_confirmed",
        "ai_consent",
        "uploaded_at",
        "document_actions",
    )
    list_filter = ("file_type", "is_confirmed", "ai_consent", "extraction_method", "uploaded_at")
    search_fields = (
        "original_filename",
        "extracted_name",
        "extracted_email",
        "extracted_skills",
        "user__username",
        "user__email",
    )
    ordering = ("-uploaded_at",)
    readonly_fields = ("uploaded_at", "document_actions")
    inlines = [ResumeParsedDataInline]

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                "<int:resume_id>/download/",
                self.admin_site.admin_view(self.download_file_view),
                name="resumes_resume_download",
            ),
        ]
        return custom_urls + urls

    def download_file_view(self, request, resume_id):
        resume = Resume.objects.filter(id=resume_id).first()
        if not resume or not resume.file or not os.path.exists(resume.file.path):
            return HttpResponse("No uploaded file attached to this resume record.", status=404)
        inline = request.GET.get("inline") == "1"
        return FileResponse(
            open(resume.file.path, "rb"),
            as_attachment=not inline,
            filename=resume.original_filename or os.path.basename(resume.file.name),
        )

    @admin.display(description="Uploaded Document")
    def document_actions(self, obj):
        if not obj.file:
            return "Manual Entry (no file)"
        view_url = reverse("admin:resumes_resume_download", args=[obj.id]) + "?inline=1"
        dl_url = reverse("admin:resumes_resume_download", args=[obj.id])
        return format_html(
            '<a href="{}" target="_blank" style="font-weight:600;">View</a> &nbsp;|&nbsp; '
            '<a href="{}" style="font-weight:600;">Download</a>',
            view_url,
            dl_url,
        )


@admin.register(ResumeParsedData)
class ResumeParsedDataAdmin(admin.ModelAdmin):
    list_display = ("id", "resume", "full_name", "email", "degree", "updated_at")
    search_fields = ("full_name", "email", "technical_skills", "resume__user__username")
    ordering = ("-updated_at",)
