from django.urls import path
from .apis import NotificationListApi, NotificationDetailApi, NotificationUnreadCountApi, NotificationReadApi, NotificationReadAllApi, NotificationPreferencesApi

PREFIX = "workspaces/<uuid:workspace_id>/notifications/"

urlpatterns = [
    path(PREFIX, NotificationListApi.as_view(), name="notification-list"),
    path(PREFIX + "unread-count/", NotificationUnreadCountApi.as_view(), name="notification-unread-count"),
    path(PREFIX + "read-all/", NotificationReadAllApi.as_view(), name="notification-read-all"),
    path(PREFIX + "preferences/", NotificationPreferencesApi.as_view(), name="notification-preferences"),
    path(PREFIX + "<uuid:notification_id>/", NotificationDetailApi.as_view(), name="notification-detail"),
    path(PREFIX + "<uuid:notification_id>/read/", NotificationReadApi.as_view(), name="notification-read"),
]
