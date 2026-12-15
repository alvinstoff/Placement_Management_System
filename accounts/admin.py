from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import Group
from .console import FacultyAdmin
from .models import Activity, Branch, LoginSession, StudentProfile, User

admin.site.unregister(Group)


@admin.register(User)
class PlacementUserAdmin(FacultyAdmin, UserAdmin):
    can_add = can_delete = False      # the website's own forms ask for the right details
    list_display = ("username", "first_name", "last_name", "role", "email", "is_active")
    list_filter = ("role", "is_active")
    readonly_fields = ("role", "last_login", "date_joined")
    fieldsets = (
        (None, {"fields": ("username", "password", "role", "is_active")}),
        ("Details", {"fields": ("first_name", "last_name", "email", "phone", "photo")}),
        ("Dates", {"fields": ("last_login", "date_joined")}),
    )


@admin.register(StudentProfile)
class StudentProfileAdmin(FacultyAdmin):
    can_add = can_delete = False
    list_display = ("roll_no", "user", "branch", "batch", "cgpa", "backlogs", "verified")
    list_filter = ("branch", "batch", "verified")
    search_fields = ("roll_no", "user__first_name", "user__last_name", "skills")
    readonly_fields = ("user",)


@admin.register(Branch)
class BranchAdmin(FacultyAdmin):
    list_display = ("code", "name")


@admin.register(LoginSession)
class LoginSessionAdmin(FacultyAdmin):
    can_add = can_change = can_delete = False
    list_display = ("user", "device", "remember", "started", "last_seen")


@admin.register(Activity)
class ActivityAdmin(FacultyAdmin):
    can_add = can_change = can_delete = False
    list_display = ("at", "who", "what")
