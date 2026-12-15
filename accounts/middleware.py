from django.utils import timezone
from .models import LoginSession


class SessionActivityMiddleware:
    """Renews the session while its owner is using the site.

    Open pages also refresh themselves in the background. Those requests carry a header and do not
    count as activity, so an unattended computer still signs out on time.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated and request.headers.get("X-Background") != "1":
            now = timezone.now()
            request.session["last_seen"] = now.timestamp()      # changing the session renews its expiry
            LoginSession.objects.filter(session_key=request.session.session_key).update(last_seen=now)
        return self.get_response(request)
