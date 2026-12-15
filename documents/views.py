from pathlib import Path
from django.conf import settings
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import ProtectedError, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.views.static import serve
from accounts.models import Activity
from accounts.permissions import faculty_only, members_only, student_only
from .forms import DocumentFilterForm, DocumentForm, ReviewForm
from .models import Document


def send_private_file(file, title, download=False):
    """Every private file leaves through here, after the calling view has checked who is asking."""
    try:
        handle = file.open("rb")
    except FileNotFoundError:
        raise Http404("This file is missing from the server.")
    kind = Path(file.name).suffix
    response = FileResponse(handle, as_attachment=download or kind != ".pdf", filename=(slugify(title) or "document") + kind)
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    return response


def public_image(request, path):
    """Logos, photos and notice pictures. Private documents are in another folder, so they cannot be reached here."""
    response = serve(request, path, document_root=settings.MEDIA_ROOT)
    response["X-Content-Type-Options"] = "nosniff"
    return response


def own_document(request, pk):
    """Finds a document and makes sure it belongs to the student who is asking."""
    document = get_object_or_404(Document, pk=pk)
    if document.owner_id != request.user.pk:
        raise PermissionDenied("This document belongs to someone else.")
    return document


@members_only
def document_list(request):
    documents = Document.objects.select_related("owner__student")
    if request.user.is_student:
        documents = documents.filter(owner=request.user)
    form = DocumentFilterForm(request.GET)
    if form.is_valid():
        f = form.cleaned_data
        if f["q"]:
            documents = documents.filter(Q(title__icontains=f["q"]) | Q(owner__first_name__icontains=f["q"]) | Q(owner__last_name__icontains=f["q"]) | Q(owner__student__roll_no__icontains=f["q"]))
        if f["kind"]:
            documents = documents.filter(kind=f["kind"])
        if f["state"]:
            documents = documents.filter(state=f["state"])
    return render(request, "documents/document_list.html", {"page": Paginator(documents, 12).get_page(request.GET.get("page")), "form": form})


@student_only
def document_upload(request):
    form = DocumentForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        form.instance.owner = request.user
        document = form.save()
        Activity.log(request.user, f"uploaded {document}")
        messages.success(request, f"{document} is uploaded. Faculty will check it.")
        return redirect("document_list")
    return render(request, "documents/document_form.html", {"form": form})


@student_only
def document_edit(request, pk):
    document = own_document(request, pk)
    form = DocumentForm(request.POST or None, request.FILES or None, instance=document)
    if request.method == "POST" and form.is_valid():
        if "file" in form.changed_data:      # a new file has to be checked again
            document.state, document.remark = "pending", ""
        form.save()
        Activity.log(request.user, f"updated {document}")
        messages.success(request, f"{document} is saved.")
        return redirect("document_list")
    return render(request, "documents/document_form.html", {"form": form, "document": Document.objects.get(pk=pk)})


@student_only
def document_delete(request, pk):
    document = own_document(request, pk)
    if request.method == "POST":
        try:
            document.delete()
        except ProtectedError:
            messages.error(request, f"{document} is attached to an application. Replace its file instead, or withdraw the application first.")
        else:
            Activity.log(request.user, f"deleted {document}")
            messages.success(request, f"{document} is deleted.")
        return redirect("document_list")
    return render(request, "confirm_delete.html", {"thing": document, "warning": "The file will be removed from the server.", "back": "document_list"})


@members_only
def document_open(request, pk):
    document = get_object_or_404(Document, pk=pk)
    if not request.user.is_faculty:
        own_document(request, pk)
    return send_private_file(document.file, f"{document.owner} {document.title}", "download" in request.GET)


@faculty_only
def document_review(request, pk):
    document = get_object_or_404(Document.objects.select_related("owner__student"), pk=pk)
    form = ReviewForm(request.POST or None, instance=document)
    if request.method == "POST" and form.is_valid():
        form.save()
        Activity.log(request.user, f"checked {document} from {document.owner}")
        messages.success(request, f"{document} from {document.owner}: {document.get_state_display().lower()}.")
        return redirect("document_list")
    return render(request, "documents/document_review.html", {"form": form, "document": document})
