from django.contrib import admin
from .models import NotificationEvent, Notification, NotificationPreference, NotificationReminderSettings, EmailDelivery, EmailAttempt


class ReadOnlyNotificationAdmin(admin.ModelAdmin):
    list_per_page = 50
    show_full_result_count = False
    actions = None

    def has_module_permission(self, request):
        return request.user.is_active and request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_active and request.user.is_superuser

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(NotificationEvent)
class NotificationEventAdmin(ReadOnlyNotificationAdmin):
    list_display = ("id", "workspace_id", "event_type", "resource_type", "resource_id", "status", "attempts", "created_at")
    list_filter = ("status", "event_type")
    exclude = ("payload",)


@admin.register(Notification)
class NotificationAdmin(ReadOnlyNotificationAdmin):
    list_display = ("id", "event_id", "recipient_id", "category", "in_app", "created_at", "read_at")
    list_filter = ("category", "in_app")


@admin.register(EmailDelivery)
class EmailDeliveryAdmin(ReadOnlyNotificationAdmin):
    list_display = ("id", "workspace_id", "member_id", "invitation_id", "mode", "status", "attempts", "due_at", "finished_at", "error_code")
    list_filter = ("mode", "status")
    exclude = ("encrypted_token",)
    def get_queryset(self, request):
        return super().get_queryset(request).defer("encrypted_token")


@admin.register(EmailAttempt)
class EmailAttemptAdmin(ReadOnlyNotificationAdmin):
    list_display = ("id", "delivery_id", "number", "status", "started_at", "finished_at", "error_code")
    list_filter = ("status",)


admin.site.register(NotificationPreference, ReadOnlyNotificationAdmin)
admin.site.register(NotificationReminderSettings, ReadOnlyNotificationAdmin)
