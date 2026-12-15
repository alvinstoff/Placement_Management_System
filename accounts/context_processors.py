from .models import Activity

MENUS = {
    "student": [("dashboard", "Dashboard"), ("drive_list", "Drives"), ("application_list", "My applications"), ("document_list", "My documents"), ("notice_list", "Notices")],
    "faculty": [("dashboard", "Dashboard"), ("drive_list", "Drives"), ("company_list", "Companies"), ("student_list", "Students"), ("application_list", "Applications"), ("document_list", "Documents"), ("notice_list", "Notices"), ("session_list", "Sessions")],
}
# Pages that belong under a menu item
SECTIONS = ("drive", "company", "student", "application", "document", "notice", "session")


def site(request):
    """Values every page needs. Added to each template by TEMPLATES in settings.py."""
    user = request.user if hasattr(request, "user") else None
    signed_in = bool(user and user.is_authenticated)
    if request.headers.get("X-Background") != "1":
        request.session["visit_count"] = request.session.get("visit_count", 0) + 1
    page = request.resolver_match.url_name or "" if request.resolver_match else ""
    section = next((s + "_list" for s in SECTIONS if page.startswith(s)), page)
    theme = request.COOKIES.get("placement_theme")
    return {
        "menu": MENUS[user.role] if signed_in else [],
        "section": section,
        "theme": theme if theme in ("light", "dark") else "",
        "show_cookie_note": "placement_notice" not in request.COOKIES,
        "visit_count": request.session.get("visit_count", 0),
        "stamp": Activity.objects.values_list("id", flat=True).first() or 0,
        "session_seconds": request.session.get_expiry_age() if signed_in else 0,
    }
