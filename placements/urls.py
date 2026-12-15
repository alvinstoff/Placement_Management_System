from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("dashboard/", views.dashboard, name="dashboard"),

    path("drives/", views.drive_list, name="drive_list"),
    path("drives/add/", views.drive_add, name="drive_add"),
    path("drives/<int:pk>/", views.drive_detail, name="drive_detail"),
    path("drives/<int:pk>/edit/", views.drive_edit, name="drive_edit"),
    path("drives/<int:pk>/delete/", views.drive_delete, name="drive_delete"),
    path("drives/<int:pk>/file/", views.drive_file, name="drive_file"),
    path("drives/<int:pk>/bulk/", views.drive_bulk, name="drive_bulk"),
    path("drives/<int:pk>/apply/", views.application_add, name="application_add"),

    path("applications/", views.application_list, name="application_list"),
    path("applications/export/", views.application_export, name="application_export"),
    path("applications/<int:pk>/", views.application_detail, name="application_detail"),
    path("applications/<int:pk>/edit/", views.application_edit, name="application_edit"),
    path("applications/<int:pk>/withdraw/", views.application_delete, name="application_delete"),
    path("applications/<int:pk>/offer/", views.application_offer, name="application_offer"),

    path("companies/", views.company_list, name="company_list"),
    path("companies/add/", views.company_add, name="company_add"),
    path("companies/<int:pk>/", views.company_detail, name="company_detail"),
    path("companies/<int:pk>/edit/", views.company_edit, name="company_edit"),
    path("companies/<int:pk>/delete/", views.company_delete, name="company_delete"),

    path("notices/", views.notice_list, name="notice_list"),
    path("notices/add/", views.notice_add, name="notice_add"),
    path("notices/<int:pk>/edit/", views.notice_edit, name="notice_edit"),
    path("notices/<int:pk>/delete/", views.notice_delete, name="notice_delete"),
    path("notices/<int:pk>/file/", views.notice_file, name="notice_file"),
]
