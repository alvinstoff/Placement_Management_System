from django.contrib import messages
from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout, update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST
from placements.models import Application
from .forms import FacultyAccountForm, RegisterForm, StudentFilterForm, StudentProfileForm, UserFieldsForm
from .models import Activity, LoginSession, StudentProfile, User
from .permissions import faculty_only, members_only

YEAR = 365 * 24 * 3600
MAX_TRIES = 5


def access_denied(request, exception=None):
    return render(request, "403.html", {"reason": str(exception or "")}, status=403)


# ---------------------------------------------------------------- sign in, register, sign out

def sign_in(request, user, remember):
    """auth_login gives the session a new key. signals.py then sets how long it lasts."""
    request.remember_me = remember
    auth_login(request, user, backend="django.contrib.auth.backends.ModelBackend")


@never_cache
def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    # A signed cookie remembers which login this browser used last.
    role = request.GET.get("as") or request.get_signed_cookie("placement_entrance", default="student")
    ctx = {"role": role if role in User.Role.values else "student", "next": request.GET.get("next", "")}
    if request.method == "POST":
        role, username = request.POST.get("role", ""), request.POST.get("username", "").strip().lower()[:150]
        ctx = {"role": role, "username": username, "next": request.POST.get("next", "")}
        key = "tries:" + username.encode().hex()
        tries = cache.get(key, 0)
        if tries >= MAX_TRIES:
            return render(request, "accounts/login.html", {**ctx, "error": "Too many tries. Wait a minute, then try again."}, status=429)
        user = authenticate(request, username=username, password=request.POST.get("password", ""))
        if user is None or user.role != role:
            cache.set(key, tries + 1, 60)
            return render(request, "accounts/login.html", {**ctx, "error": "Username or password is not right for this login."}, status=401)
        cache.delete(key)
        sign_in(request, user, bool(request.POST.get("remember")))
        safe = url_has_allowed_host_and_scheme(ctx["next"], {request.get_host()}, request.is_secure())
        response = redirect(ctx["next"] if safe else "dashboard")
        response.set_signed_cookie("placement_entrance", role, max_age=YEAR, httponly=True, samesite="Lax", secure=request.is_secure())
        return response
    return render(request, "accounts/login.html", ctx)


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        sign_in(request, user, False)
        Activity.log(user, "registered as a student")
        messages.success(request, "Your account is ready. Upload a resume next, so you can apply to drives.")
        return redirect("dashboard")
    return render(request, "accounts/register.html", {"form": form})


@require_POST
def logout_view(request):
    auth_logout(request)
    messages.info(request, "You are signed out.")
    return redirect("login")


# ---------------------------------------------------------------- own profile

@members_only
def profile(request):
    user = request.user
    student = getattr(user, "student", None)
    which = request.POST.get("which")
    form = UserFieldsForm(request.POST if which == "details" else None, request.FILES if which == "details" else None, instance=user)
    study = StudentProfileForm(request.POST if which == "details" else None, instance=student, locked=student.verified) if student else None
    password = PasswordChangeForm(user, request.POST if which == "password" else None)
    password.fields["old_password"].widget.attrs.pop("autofocus", None)
    if which == "details" and form.is_valid() and (study is None or study.is_valid()):
        with transaction.atomic():
            form.save()
            if study:
                study.save()
        Activity.log(user, "updated their profile")
        messages.success(request, "Profile saved.")
        return redirect("profile")
    if which == "password" and password.is_valid():
        old = request.session.session_key
        password.save()
        update_session_auth_hash(request, user)      # this browser stays in, every other one is signed out
        request.session.save()
        LoginSession.objects.filter(user=user).exclude(session_key=old).delete()
        LoginSession.objects.filter(session_key=old).update(session_key=request.session.session_key)
        messages.success(request, "Password changed. Other devices are signed out.")
        return redirect("profile")
    user.refresh_from_db()      # a rejected form must not show its values in the page header
    return render(request, "accounts/profile.html", {"form": form, "study": study, "password": password, "student": student,
                                                     "here": LoginSession.objects.filter(session_key=request.session.session_key).first()})


# ---------------------------------------------------------------- students, for faculty

@faculty_only
def student_list(request):
    placed = Application.objects.filter(student=OuterRef("pk"), status="selected")
    students = StudentProfile.objects.select_related("user", "branch").annotate(placed=Exists(placed))
    form = StudentFilterForm(request.GET)
    if form.is_valid():
        f = form.cleaned_data
        if f["q"]:
            for word in f["q"].split():
                students = students.filter(Q(user__first_name__icontains=word) | Q(user__last_name__icontains=word) | Q(roll_no__icontains=word) | Q(skills__icontains=word))
        if f["branch"]:
            students = students.filter(branch=f["branch"])
        if f["batch"]:
            students = students.filter(batch=f["batch"])
        if f["min_cgpa"] is not None:
            students = students.filter(cgpa__gte=f["min_cgpa"])
        students = students.filter(user__is_active=f["state"] != "closed")
        students = {"placed": students.filter(placed=True), "unplaced": students.filter(placed=False), "unverified": students.filter(verified=False)}.get(f["state"], students)
    return render(request, "accounts/student_list.html", {"page": Paginator(students, 12).get_page(request.GET.get("page")), "form": form})


@faculty_only
def student_detail(request, pk):
    student = get_object_or_404(StudentProfile.objects.select_related("user", "branch"), pk=pk)
    return render(request, "accounts/student_detail.html", {
        "student": student, "documents": student.user.documents.all(),
        "applications": student.applications.select_related("drive__company"),
    })


@faculty_only
def student_edit(request, pk):
    student = get_object_or_404(StudentProfile, pk=pk)
    form = UserFieldsForm(request.POST or None, request.FILES or None, instance=student.user)
    study = StudentProfileForm(request.POST or None, instance=student)
    if request.method == "POST" and form.is_valid() and study.is_valid():
        with transaction.atomic():
            form.save()
            study.save()
        Activity.log(request.user, f"updated {student}")
        messages.success(request, "Student details saved.")
        return redirect("student_detail", pk=pk)
    return render(request, "accounts/student_form.html", {"form": form, "study": study, "student": StudentProfile.objects.select_related("user").get(pk=pk)})


@require_POST
@faculty_only
def student_verify(request, pk):
    student = get_object_or_404(StudentProfile, pk=pk)
    student.verified = not student.verified
    student.save(update_fields=["verified"])
    Activity.log(request.user, f"{'verified' if student.verified else 'reopened'} the marks of {student}")
    messages.success(request, f"{student.user} is verified." if student.verified else f"{student.user} can edit their marks again.")
    return redirect("student_detail", pk=pk)


def end_sessions(rows):
    rows = list(rows)
    Session.objects.filter(session_key__in=[r.session_key for r in rows]).delete()
    LoginSession.objects.filter(pk__in=[r.pk for r in rows]).delete()


@require_POST
@faculty_only
def student_toggle(request, pk):
    """Closing an account keeps its applications. Deleting it would lose them."""
    student = get_object_or_404(StudentProfile.objects.select_related("user"), pk=pk)
    user = student.user
    user.is_active = not user.is_active
    user.save(update_fields=["is_active"])
    if not user.is_active:
        end_sessions(LoginSession.objects.filter(user=user))
    Activity.log(request.user, f"{'reopened' if user.is_active else 'closed'} the account of {user}")
    messages.success(request, f"{user}'s account is {'open' if user.is_active else 'closed'}.")
    return redirect("student_detail", pk=pk)


@faculty_only
def faculty_add(request):
    form = FacultyAccountForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        Activity.log(request.user, f"added faculty member {user}")
        messages.success(request, f"{user} can now sign in as faculty.")
        return redirect("session_list")
    return render(request, "accounts/faculty_form.html", {"form": form})


# ---------------------------------------------------------------- sessions and live updates

@faculty_only
def session_list(request):
    ends = dict(Session.objects.filter(expire_date__gt=timezone.now()).values_list("session_key", "expire_date"))
    LoginSession.objects.exclude(session_key__in=ends).delete()      # tidy up sessions that ran out
    rows = list(LoginSession.objects.select_related("user"))
    for r in rows:
        r.ends, r.here = ends.get(r.session_key), r.session_key == request.session.session_key
    return render(request, "accounts/session_list.html", {"rows": rows, "log": Activity.objects.all()[:30], "faculty": User.objects.filter(role="faculty", is_active=True).order_by("first_name")})


@require_POST
@faculty_only
def session_end(request, pk):
    row = get_object_or_404(LoginSession, pk=pk)
    if row.session_key == request.session.session_key:
        messages.error(request, "That is this browser. Use Sign out instead.")
    else:
        end_sessions([row])
        Activity.log(request.user, f"signed out {row.user}")
        messages.success(request, f"{row.user} is signed out on {row.device}.")
    return redirect("session_list")


@require_GET
def stamp(request):
    """Open pages ask for this every few seconds and reload their live parts when the number changes."""
    signed_in = request.user.is_authenticated
    return JsonResponse({"stamp": Activity.objects.values_list("id", flat=True).first() or 0, "signed_in": signed_in,
                         "seconds": request.session.get_expiry_age() if signed_in else 0})
