"""The one place that decides who may open a page. Every view that is not public uses one of these."""
from functools import wraps
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.views.decorators.cache import never_cache


def role_required(*roles):
    """Visitors go to the login page. Signed-in people with the wrong role get the 403 page,
    even when they type the address by hand."""
    def decorator(view):
        @login_required
        @never_cache
        @wraps(view)
        def inner(request, *args, **kwargs):
            if request.user.role not in roles:
                raise PermissionDenied("This page is for " + " or ".join(roles) + " accounts.")
            return view(request, *args, **kwargs)
        return inner
    return decorator


student_only = role_required("student")
faculty_only = role_required("faculty")
members_only = role_required("student", "faculty")
