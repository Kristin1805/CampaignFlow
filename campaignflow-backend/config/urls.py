from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("campaignflow.authentication.urls")),
    path("api/", include("campaignflow.organization.urls")),
    path("api/", include("campaignflow.clients.urls")),
    path("api/", include("campaignflow.campaigns.urls")),
    path("api/", include("campaignflow.tasks.urls")),
    path("api/", include("campaignflow.documents.urls")),
    path("api/", include("campaignflow.approvals.urls")),
    path("api/", include("campaignflow.optimizer.urls")),
    path("api/", include("campaignflow.content.urls")),
    path("api/", include("campaignflow.media.urls")),
    path("api/", include("campaignflow.utm.urls")),
    path("api/", include("campaignflow.analytics.urls")),
    path("api/", include("campaignflow.dashboard.urls")),
    path("api/", include("campaignflow.notifications.urls")),
    path("api/", include("campaignflow.comments.urls")),
    path("api/", include("campaignflow.exports.urls")),
    path("api/", include("campaignflow.imports.urls")),
    path("api/", include("campaignflow.reports.urls")),
    path("api/", include("campaignflow.calendar_app.urls")),
    path("api/", include("campaignflow.audit.urls")),
]