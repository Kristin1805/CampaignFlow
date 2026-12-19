from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .constants import USER_ADMIN_PAGE_SIZE, USER_ADMIN_DEFAULT_ORDERING
from .forms import CustomUserCreationForm, CustomUserChangeForm
from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    model = User
    form = CustomUserChangeForm
    add_form = CustomUserCreationForm

    list_display = ("id", "email", "nickname", "first_name", "last_name", "is_active", "is_staff", "is_superuser")
    search_fields = ("=id", "email", "nickname", "first_name", "last_name")
    list_filter = ("is_active", "is_staff", "is_superuser")
    ordering = USER_ADMIN_DEFAULT_ORDERING

    list_per_page = USER_ADMIN_PAGE_SIZE
    list_max_show_all = 0
    show_full_result_count = False
    show_facets = admin.ShowFacets.NEVER
    sortable_by = ()
    list_select_related = False
    actions = None

    readonly_fields = ("id", "last_login", "date_joined")

    fieldsets = (
        (None, {"fields": ("id", "email", "password")}),
        ("Personal information", {"fields": ("nickname", "first_name", "last_name")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )

    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("email", "nickname", "first_name", "last_name", "password1", "password2"),
        }),
    )

    @staticmethod
    def has_system_access(request):
        return request.user.is_active and request.user.is_superuser

    def has_module_permission(self, request):
        return self.has_system_access(request)

    def has_view_permission(self, request, obj=None):
        return self.has_system_access(request)

    def has_add_permission(self, request):
        return self.has_system_access(request)

    def has_change_permission(self, request, obj=None):
        return self.has_system_access(request)

    def has_delete_permission(self, request, obj=None):
        return False

    def get_queryset(self, request):
        queryset = super().get_queryset(request)

        if request.resolver_match and request.resolver_match.url_name == "authentication_user_changelist":
            return queryset.defer("password")

        return queryset