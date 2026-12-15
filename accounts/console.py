"""Shared rules for the admin console at /admin/: faculty only."""
from django.contrib import admin
from .models import Activity

admin.site.site_header = "Placement Management System, admin console"
admin.site.site_title = "Placements"
admin.site.index_title = "Records"


def is_faculty(request):
    return request.user.is_active and getattr(request.user, "role", "") == "faculty"


class FacultyAdmin(admin.ModelAdmin):
    can_add = can_change = can_delete = True

    def has_module_permission(self, request):
        return is_faculty(request)

    def has_view_permission(self, request, obj=None):
        return is_faculty(request)

    def has_add_permission(self, request, obj=None):
        return is_faculty(request) and self.can_add

    def has_change_permission(self, request, obj=None):
        return is_faculty(request) and self.can_change

    def has_delete_permission(self, request, obj=None):
        return is_faculty(request) and self.can_delete

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        Activity.log(request.user, f"{'changed' if change else 'added'} {obj._meta.verbose_name} {obj} in the console")
