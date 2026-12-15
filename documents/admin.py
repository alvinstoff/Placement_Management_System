from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html
from accounts.console import FacultyAdmin
from .models import Document


@admin.register(Document)
class DocumentAdmin(FacultyAdmin):
    can_add = False
    list_display = ("title", "kind", "owner", "state", "uploaded")
    list_filter = ("kind", "state")
    search_fields = ("title", "owner__first_name", "owner__last_name")
    fields = ("owner", "kind", "title", "open_file", "state", "remark")
    readonly_fields = ("owner", "open_file")

    @admin.display(description="File")
    def open_file(self, obj):
        return format_html('<a href="{}">Open file</a>', reverse("document_open", args=[obj.pk]))
