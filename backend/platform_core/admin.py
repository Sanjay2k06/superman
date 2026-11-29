from django.contrib import admin
from .models import (
    AIConfig,
    Company,
    InterviewSetupPreference,
    JobRole,
    PlatformResource,
    RAGChunk,
    RAGDocument,
    RAGRetrievalLog,
    Subscription,
    TestTemplate,
    UsageRecord,
)

admin.site.register(Company)
admin.site.register(JobRole)
admin.site.register(TestTemplate)
admin.site.register(AIConfig)
admin.site.register(Subscription)
admin.site.register(UsageRecord)
admin.site.register(InterviewSetupPreference)
admin.site.register(PlatformResource)
admin.site.register(RAGDocument)
admin.site.register(RAGChunk)
admin.site.register(RAGRetrievalLog)
