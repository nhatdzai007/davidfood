from django.contrib import admin
from apps.core.management_registry import REGISTRY

admin.site.site_header = 'Quản trị DavidFood'
admin.site.site_title = 'DavidFood'
admin.site.index_title = 'Quản lý dữ liệu'


class SafeAdmin(admin.ModelAdmin):
    list_per_page = 25

    def has_delete_permission(self, request, obj=None):
        return False

    def has_module_permission(self, request):
        return request.user.is_active and request.user.role == 'admin'

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_change_permission(self, request, obj=None):
        return False  # All changes go through audited management screens and services.

    def has_add_permission(self, request):
        return False


for model, _title, _fields, columns in REGISTRY.values():
    admin.site.register(model, type(model.__name__ + 'Admin', (SafeAdmin,), {'list_display': ['id'] + columns,
        'search_fields': [f.name for f in model._meta.fields if f.get_internal_type() in ('CharField', 'EmailField')]}))
