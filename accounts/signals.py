"""Runs on every sign-in and sign-out, whether through the website or through /admin/."""
from django.conf import settings
from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.dispatch import receiver
from .models import Activity, LoginSession


def device_name(request):
    ua = request.headers.get("User-Agent", "")
    browsers = (("Edg", "Edge"), ("OPR", "Opera"), ("Firefox", "Firefox"), ("Chrome", "Chrome"), ("Safari", "Safari"))
    systems = (("Windows", "Windows"), ("Android", "Android"), ("iPhone", "iPhone"), ("Mac", "Mac"), ("Linux", "Linux"))
    browser = next((name for key, name in browsers if key in ua), "Browser")
    system = next((name for key, name in systems if key in ua), "unknown device")
    return f"{browser} on {system}"


@receiver(user_logged_in)
def open_session(sender, request, user, **kwargs):
    remember = getattr(request, "remember_me", False)
    # 0 = the cookie ends with the browser, and the server ends it after SESSION_COOKIE_AGE without activity
    request.session.set_expiry(settings.REMEMBER_ME_AGE if remember else 0)
    request.session.save()
    LoginSession.objects.update_or_create(
        session_key=request.session.session_key, defaults={"user": user, "device": device_name(request), "remember": remember})
    Activity.log(user, "signed in")


@receiver(user_logged_out)
def close_session(sender, request, user, **kwargs):
    if user:
        LoginSession.objects.filter(session_key=request.session.session_key).delete()
        Activity.log(user, "signed out")
