from django.contrib import admin
from accounts.console import FacultyAdmin
from .models import Application, Company, Drive, Notice


@admin.register(Company)
class CompanyAdmin(FacultyAdmin):
    list_display = ("name", "industry", "location")
    list_filter = ("industry",)
    search_fields = ("name", "location")


@admin.register(Drive)
class DriveAdmin(FacultyAdmin):
    list_display = ("title", "company", "kind", "package", "deadline", "published")
    list_filter = ("kind", "published", "branches")
    search_fields = ("title", "company__name")
    filter_horizontal = ("branches",)
    exclude = ("job_file",)


@admin.register(Application)
class ApplicationAdmin(FacultyAdmin):
    can_add = can_change = can_delete = False      # changed on the website, which records the history
    list_display = ("student", "drive", "status", "applied")
    list_filter = ("status", "drive__company")
    search_fields = ("student__roll_no", "student__user__first_name", "drive__title")
    exclude = ("offer_letter",)


@admin.register(Notice)
class NoticeAdmin(FacultyAdmin):
    list_display = ("title", "pinned", "created")
    exclude = ("author", "attachment")
