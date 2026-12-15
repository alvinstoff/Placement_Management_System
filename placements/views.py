import csv
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Avg, Count, Max, ProtectedError, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from accounts.models import Activity, Branch, StudentProfile
from accounts.permissions import faculty_only, members_only, student_only
from documents.models import Document
from documents.views import send_private_file
from .forms import ApplicationFilterForm, ApplyForm, CompanyFilterForm, CompanyForm, DecisionForm, DriveFilterForm, DriveForm, NoticeForm
from .models import Application, Company, Drive, Notice


def paged(request, items, size=12):
    return Paginator(items, size).get_page(request.GET.get("page"))


def save_form(request, form, done):
    """The last step of every add and edit page: save, log and tell the person."""
    thing = form.save()
    Activity.log(request.user, f"{done} {thing}")
    messages.success(request, f"{thing} is {done}.")
    return thing


# ---------------------------------------------------------------- home and dashboard

def home(request):
    today = timezone.localdate()
    drives = Drive.objects.filter(published=True, deadline__gte=today).select_related("company").prefetch_related("branches")
    selected = Application.objects.filter(status="selected")
    return render(request, "placements/home.html", {
        "drives": drives[:4], "open_count": drives.count(), "company_count": Company.objects.count(),
        "placed_count": selected.values("student").distinct().count(), "best": selected.aggregate(n=Max("drive__package"))["n"],
        "notices": Notice.objects.all()[:3], "companies": Company.objects.exclude(logo="")[:8],
    })


@members_only
def dashboard(request):
    return faculty_dashboard(request) if request.user.is_faculty else student_dashboard(request)


def student_dashboard(request):
    student, today = request.user.student, timezone.localdate()
    mine = student.applications.select_related("drive__company")
    tried = mine.values_list("drive_id", flat=True)
    open_drives = Drive.objects.filter(published=True, deadline__gte=today).exclude(pk__in=tried).select_related("company").prefetch_related("branches")
    recent = {d.pk: d for d in Drive.objects.filter(pk__in=request.session.get("recent_drives", []), published=True).select_related("company")}
    steps = [
        ("Add your photo", bool(request.user.photo), "profile"),
        ("Upload a resume", request.user.documents.filter(kind="resume").exists(), "document_upload"),
        ("List your skills", bool(student.skills), "profile"),
        ("Apply to a drive", mine.exists(), "drive_list"),
    ]
    return render(request, "placements/student_dashboard.html", {
        "student": student, "applications": mine[:4], "matches": [d for d in open_drives if d.is_eligible(student)][:4],
        "interview": mine.filter(status="interview", interview_at__gte=timezone.now()).order_by("interview_at").first(), "offer": mine.filter(status="selected").first(),
        "steps": steps, "steps_left": sum(not done for _, done, _ in steps), "notices": Notice.objects.all()[:3],
        "recent": [recent[pk] for pk in request.session.get("recent_drives", []) if pk in recent],
    })


def faculty_dashboard(request):
    today, total = timezone.localdate(), StudentProfile.objects.filter(user__is_active=True).count()
    counts = dict(Application.objects.values_list("status").annotate(Count("id")).order_by())
    most = max(counts.values(), default=1)
    selected = Application.objects.filter(status="selected")
    placed = selected.values("student").distinct().count()
    branches = Branch.objects.annotate(all=Count("students", filter=Q(students__user__is_active=True), distinct=True),
                                       placed=Count("students", filter=Q(students__user__is_active=True, students__applications__status="selected"), distinct=True)).filter(all__gt=0)
    return render(request, "placements/faculty_dashboard.html", {
        "total": total, "placed": placed, "average": selected.aggregate(n=Avg("drive__package"))["n"], "best": selected.aggregate(n=Max("drive__package"))["n"],
        "stages": [{"value": s.value, "label": s.label, "n": counts.get(s.value, 0), "pct": round(100 * counts.get(s.value, 0) / most)} for s in Application.Status],
        "branches": [{"b": b, "pct": round(100 * b.placed / b.all)} for b in branches],
        "closing": Drive.objects.filter(published=True, deadline__gte=today).select_related("company").annotate(n=Count("applications"))[:5],
        "to_verify": StudentProfile.objects.filter(verified=False, user__is_active=True).count(), "to_check": Document.objects.filter(state="pending").count(),
        "new": counts.get("applied", 0), "interviews": Application.objects.filter(status="interview", interview_at__gte=timezone.now()).select_related("student__user", "drive__company").order_by("interview_at")[:5],
        "log": Activity.objects.all()[:7],
    })


# ---------------------------------------------------------------- drives

def visible_drives(user):
    """Faculty see every drive. Everyone else sees only published ones."""
    drives = Drive.objects.select_related("company").prefetch_related("branches")
    return drives if user.is_authenticated and user.is_faculty else drives.filter(published=True)


def drive_list(request):
    drives, today = visible_drives(request.user), timezone.localdate()
    form = DriveFilterForm(request.GET)
    student = request.user.student if request.user.is_authenticated and request.user.is_student else None
    only_mine = bool(student and request.GET.get("eligible"))
    if form.is_valid():
        f = form.cleaned_data
        if f["q"]:
            drives = drives.filter(Q(title__icontains=f["q"]) | Q(company__name__icontains=f["q"]) | Q(location__icontains=f["q"]))
        if f["branch"]:
            drives = drives.filter(branches=f["branch"])
        if f["kind"]:
            drives = drives.filter(kind=f["kind"])
        if f["min_package"] is not None:
            drives = drives.filter(package__gte=f["min_package"])
        if f["state"] == "closed":
            drives = drives.filter(deadline__lt=today)
        elif f["state"] != "all":
            drives = drives.filter(deadline__gte=today)
        if f["sort"]:
            drives = drives.order_by({"package": "-package", "new": "-created"}[f["sort"]])
    if only_mine:      # the same rules, asked of the database
        drives = drives.filter(branches=student.branch, batch=student.batch, min_cgpa__lte=student.cgpa, max_backlogs__gte=student.backlogs)
    page = paged(request, drives, 9)
    if student:
        tried = set(student.applications.values_list("drive_id", flat=True))
        for d in page:
            d.mine = "applied" if d.pk in tried else "yes" if d.is_eligible(student) else "no"
    return render(request, "placements/drive_list.html", {"page": page, "form": form, "student": student, "only_mine": only_mine})


def drive_detail(request, pk):
    drive = get_object_or_404(visible_drives(request.user), pk=pk)
    ctx = {"drive": drive}
    if request.user.is_authenticated and request.user.is_student:
        student = request.user.student
        seen = [n for n in request.session.get("recent_drives", []) if n != pk]
        request.session["recent_drives"] = [pk] + seen[:3]      # the session remembers the last four drives opened
        ctx.update(rules=drive.rules_for(student), eligible=drive.is_eligible(student), application=student.applications.filter(drive=drive).first())
    elif request.user.is_authenticated:
        ctx["applications"] = drive.applications.select_related("student__user", "student__branch", "resume")
        ctx["statuses"] = Application.Status.choices
    return render(request, "placements/drive_detail.html", ctx)


@faculty_only
def drive_add(request):
    form = DriveForm(request.POST or None, request.FILES or None, initial={"company": request.GET.get("company")})
    if request.method == "POST" and form.is_valid():
        return redirect("drive_detail", pk=save_form(request, form, "added").pk)
    return render(request, "placements/edit_form.html", {"form": form, "title": "Add a drive", "button": "Add drive", "back": "drive_list"})


@faculty_only
def drive_edit(request, pk):
    form = DriveForm(request.POST or None, request.FILES or None, instance=get_object_or_404(Drive, pk=pk))
    if request.method == "POST" and form.is_valid():
        return redirect("drive_detail", pk=save_form(request, form, "updated").pk)
    return render(request, "placements/edit_form.html", {"form": form, "title": "Edit drive", "button": "Save changes", "back": "drive_list"})


@faculty_only
def drive_delete(request, pk):
    return delete_page(request, get_object_or_404(Drive, pk=pk), "drive_list", "It will disappear from every page.",
                       "has applications, so it cannot be deleted. Edit it and turn off Published to hide it.")


def delete_page(request, thing, back, warning, blocked=""):
    """Asks first (GET), then deletes (POST). Records that others depend on are protected."""
    if request.method == "POST":
        name = str(thing)
        try:
            thing.delete()
        except ProtectedError:
            messages.error(request, f"{name} {blocked}")
        else:
            Activity.log(request.user, f"deleted {name}")
            messages.success(request, f"{name} is deleted.")
        return redirect(back)
    return render(request, "confirm_delete.html", {"thing": thing, "warning": warning, "back": back})


@members_only
def drive_file(request, pk):
    drive = get_object_or_404(visible_drives(request.user), pk=pk)
    if not drive.job_file:
        raise Http404
    return send_private_file(drive.job_file, f"{drive.company} {drive.title}")


@require_POST
@faculty_only
def drive_bulk(request, pk):
    """Moves several applicants at once from the drive page."""
    drive, status = get_object_or_404(Drive, pk=pk), request.POST.get("status")
    if status not in ("shortlisted", "rejected"):
        raise PermissionDenied("Choose Shortlisted or Not selected.")
    ids = [n for n in request.POST.getlist("pick") if n.isdigit()]
    changed = 0
    for a in drive.applications.filter(pk__in=ids).exclude(status=status):
        a.status = status
        a.save(update_fields=["status"])
        a.add_event(request.user, f"Status changed to {a.get_status_display()}")
        changed += 1
    if changed:
        Activity.log(request.user, f"updated {changed} applications for {drive}")
        messages.success(request, f"{changed} application{'s' if changed != 1 else ''} updated.")
    else:
        messages.error(request, "Tick at least one student whose status should change.")
    return redirect("drive_detail", pk=pk)


# ---------------------------------------------------------------- applications

@student_only
def application_add(request, pk):
    student, drive = request.user.student, get_object_or_404(Drive, pk=pk, published=True)
    problem = ("This drive is closed." if not drive.is_open else "You have already applied to this drive." if student.applications.filter(drive=drive).exists()
               else "You do not meet the eligibility rules for this drive." if not drive.is_eligible(student) else "")
    if problem:
        messages.error(request, problem)
        return redirect("drive_detail", pk=pk)
    if not request.user.documents.filter(kind="resume").exists():
        messages.info(request, "Upload a resume first. Then come back and apply.")
        return redirect("document_upload")
    form = ApplyForm(request.POST or None, student=student)
    if request.method == "POST" and form.is_valid():
        form.instance.student, form.instance.drive = student, drive
        try:
            with transaction.atomic():
                application = form.save()
                application.add_event(request.user, "Applied")
        except IntegrityError:      # the same form sent twice
            messages.error(request, "You have already applied to this drive.")
            return redirect("drive_detail", pk=pk)
        Activity.log(request.user, f"applied to {drive}")
        messages.success(request, f"You have applied to {drive}.")
        return redirect("application_detail", pk=application.pk)
    return render(request, "placements/apply.html", {"form": form, "drive": drive})


def filtered_applications(request):
    """Used by the list page and by the CSV export, so both always show the same records."""
    items = Application.objects.select_related("student__user", "student__branch", "drive__company", "resume")
    if request.user.is_student:
        items = items.filter(student=request.user.student)
    form = ApplicationFilterForm(request.GET)
    if form.is_valid():
        f = form.cleaned_data
        for word in f["q"].split():
            items = items.filter(Q(student__user__first_name__icontains=word) | Q(student__user__last_name__icontains=word) | Q(student__roll_no__icontains=word) | Q(drive__title__icontains=word) | Q(drive__company__name__icontains=word))
        if f["drive"]:
            items = items.filter(drive=f["drive"])
        if f["branch"]:
            items = items.filter(student__branch=f["branch"])
        if f["status"]:
            items = items.filter(status=f["status"])
    return items, form


@members_only
def application_list(request):
    items, form = filtered_applications(request)
    if request.user.is_student:
        del form.fields["branch"], form.fields["drive"]
    query = request.GET.copy()
    query.pop("page", None)
    return render(request, "placements/application_list.html", {"page": paged(request, items, 15), "form": form, "query": query.urlencode()})


@faculty_only
def application_export(request):
    response = HttpResponse("﻿", content_type="text/csv; charset=utf-8")      # the mark makes Excel read ₹ and names correctly
    response["Content-Disposition"] = 'attachment; filename="applications.csv"'
    out = csv.writer(response)
    out.writerow(["Roll number", "Name", "Branch", "CGPA", "Company", "Job", "Package (lakh)", "Status", "Applied on"])
    for a in filtered_applications(request)[0]:
        row = [a.student.roll_no, a.student.user, a.student.branch, a.student.cgpa, a.drive.company, a.drive.title, a.drive.package, a.get_status_display(), timezone.localtime(a.applied).date()]
        out.writerow(["'" + str(v) if str(v)[:1] in "=+-@" else v for v in row])      # stop a name from running as an Excel formula
    return response


def allowed_application(request, pk):
    """Students can only reach their own applications."""
    a = get_object_or_404(Application.objects.select_related("student__user", "student__branch", "drive__company", "resume"), pk=pk)
    if not request.user.is_faculty and a.student.user_id != request.user.pk:
        raise PermissionDenied("This application belongs to someone else.")
    return a


@members_only
def application_detail(request, pk):
    a = allowed_application(request, pk)
    form = None
    if request.user.is_faculty:
        before = a.status
        form = DecisionForm(request.POST or None, request.FILES or None, instance=a)
        if request.method == "POST" and form.is_valid():
            form.save()
            if a.status != before:
                a.add_event(request.user, f"Status changed to {a.get_status_display()}")
            if a.status == "interview" and {"interview_at", "venue"} & set(form.changed_data):
                a.add_event(request.user, f"Interview on {timezone.localtime(a.interview_at):%d %b at %H:%M}" + (f", {a.venue}" if a.venue else ""))
            if "offer_letter" in form.changed_data and a.offer_letter:
                a.add_event(request.user, "Offer letter added")
            Activity.log(request.user, f"updated {a}")
            messages.success(request, f"{a.student.user}: {a.get_status_display().lower()}.")
            return redirect("application_detail", pk=pk)
        if request.method == "POST":
            a = allowed_application(request, pk)      # show the saved values beside the errors
    return render(request, "placements/application_detail.html", {"a": a, "form": form, "events": a.events.all()})


def changeable_application(request, pk):
    a = allowed_application(request, pk)
    if not a.can_change:
        raise PermissionDenied("Faculty are already working on this application, or the deadline has passed.")
    return a


@student_only
def application_edit(request, pk):
    a = changeable_application(request, pk)
    form = ApplyForm(request.POST or None, instance=a, student=request.user.student)
    if request.method == "POST" and form.is_valid():
        form.save()
        a.add_event(request.user, "Application edited")
        Activity.log(request.user, f"edited the application for {a.drive}")
        messages.success(request, "Application saved.")
        return redirect("application_detail", pk=pk)
    return render(request, "placements/apply.html", {"form": form, "drive": a.drive, "application": a})


@student_only
def application_delete(request, pk):
    return delete_page(request, changeable_application(request, pk), "application_list", "You can apply again until the last day.")


@members_only
def application_offer(request, pk):
    a = allowed_application(request, pk)
    if not a.offer_letter:
        raise Http404
    return send_private_file(a.offer_letter, f"Offer letter {a.drive.company} {a.student.user}")


# ---------------------------------------------------------------- companies, for faculty

@faculty_only
def company_list(request):
    companies = Company.objects.annotate(drive_count=Count("drives", distinct=True), hired=Count("drives__applications", filter=Q(drives__applications__status="selected"), distinct=True)).order_by("name")
    form = CompanyFilterForm(request.GET)
    if form.is_valid():
        f = form.cleaned_data
        if f["q"]:
            companies = companies.filter(Q(name__icontains=f["q"]) | Q(location__icontains=f["q"]))
        if f["industry"]:
            companies = companies.filter(industry=f["industry"])
    return render(request, "placements/company_list.html", {"page": paged(request, companies), "form": form})


@faculty_only
def company_detail(request, pk):
    company = get_object_or_404(Company, pk=pk)
    return render(request, "placements/company_detail.html", {"company": company, "drives": company.drives.annotate(n=Count("applications"))})


@faculty_only
def company_add(request):
    form = CompanyForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        return redirect("company_detail", pk=save_form(request, form, "added").pk)
    return render(request, "placements/edit_form.html", {"form": form, "title": "Add a company", "button": "Add company", "back": "company_list"})


@faculty_only
def company_edit(request, pk):
    form = CompanyForm(request.POST or None, request.FILES or None, instance=get_object_or_404(Company, pk=pk))
    if request.method == "POST" and form.is_valid():
        return redirect("company_detail", pk=save_form(request, form, "updated").pk)
    return render(request, "placements/edit_form.html", {"form": form, "title": "Edit company", "button": "Save changes", "back": "company_list"})


@faculty_only
def company_delete(request, pk):
    return delete_page(request, get_object_or_404(Company, pk=pk), "company_list", "Its logo will be removed too.", "has drives, so it cannot be deleted. Delete its drives first.")


# ---------------------------------------------------------------- notices

def notice_list(request):
    notices, q = Notice.objects.select_related("author"), request.GET.get("q", "").strip()
    if q:
        notices = notices.filter(Q(title__icontains=q) | Q(body__icontains=q))
    return render(request, "placements/notice_list.html", {"page": paged(request, notices, 8), "q": q})


@faculty_only
def notice_add(request):
    form = NoticeForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        form.instance.author = request.user
        save_form(request, form, "posted")
        return redirect("notice_list")
    return render(request, "placements/edit_form.html", {"form": form, "title": "Post a notice", "button": "Post notice", "back": "notice_list"})


@faculty_only
def notice_edit(request, pk):
    form = NoticeForm(request.POST or None, request.FILES or None, instance=get_object_or_404(Notice, pk=pk))
    if request.method == "POST" and form.is_valid():
        save_form(request, form, "updated")
        return redirect("notice_list")
    return render(request, "placements/edit_form.html", {"form": form, "title": "Edit notice", "button": "Save changes", "back": "notice_list"})


@faculty_only
def notice_delete(request, pk):
    return delete_page(request, get_object_or_404(Notice, pk=pk), "notice_list", "Its picture and attachment will be removed too.")


@members_only
def notice_file(request, pk):
    notice = get_object_or_404(Notice, pk=pk)
    if not notice.attachment:
        raise Http404
    return send_private_file(notice.attachment, notice.title)
