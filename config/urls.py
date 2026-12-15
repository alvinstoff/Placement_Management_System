"""Main URL map. Each app keeps its own urls.py."""
from django.contrib import admin
from django.urls import include, path
from documents.views import public_image

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("documents/", include("documents.urls")),
    path("media/<path:path>", public_image),      # logos, photos and notice pictures only
    path("", include("placements.urls")),
]
handler403 = "accounts.views.access_denied"
