from django.contrib import admin
from .models import FinanceSettings, ExpenseCategory, Expense, MemberHourlyRate, TaskLaborCost, PerformanceRecord, FinanceRevision


class FinanceReadOnlyAdmin(admin.ModelAdmin):
    list_per_page = 50
    show_full_result_count = False
    actions = None

    def has_module_permission(self, request):
        return request.user.is_active and request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


for model in (FinanceSettings, ExpenseCategory, Expense, MemberHourlyRate, TaskLaborCost, PerformanceRecord, FinanceRevision):
    admin.register(model)(type(model.__name__ + "Admin", (FinanceReadOnlyAdmin,), {"list_display": ("id", "workspace_id", "created_at"), "__module__": __name__}))
