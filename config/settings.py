"""Project settings. Anything private or different per computer is read from the .env file."""
import os
from pathlib import Path
from django.core.management.utils import get_random_secret_key

BASE_DIR = Path(__file__).resolve().parent.parent


def load_env(path):
    """Reads NAME=value lines from .env. Real environment variables win over the file."""
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            name, sep, value = line.strip().partition("=")
            if sep and not name.startswith("#"):
                os.environ.setdefault(name.strip(), value.strip())


def secret_key():
    """The key signs sessions and cookies, so it must not be in the source code."""
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    path = BASE_DIR / ".secret_key"
    if not path.exists():
        path.write_text(get_random_secret_key(), encoding="utf-8")
    return path.read_text(encoding="utf-8")


load_env(BASE_DIR / ".env")
SECRET_KEY = secret_key()
DEBUG = os.environ.get("DEBUG", "False").lower() == "true"      # off unless .env turns it on
ALLOWED_HOSTS = [h.strip() for h in os.environ.get("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h.strip()]
CSRF_TRUSTED_ORIGINS = [f"https://{h}" for h in ALLOWED_HOSTS if h not in ("localhost", "127.0.0.1", "*")]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "whitenoise.runserver_nostatic",
    "django.contrib.staticfiles",
    "django.forms",   # lets our own upload boxes live in templates/includes/
    "accounts",       # users, roles, login, sessions
    "documents",      # private document uploads
    "placements",     # companies, drives, applications, notices
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "accounts.middleware.SessionActivityMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
        "accounts.context_processors.site",
    ]},
}]

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3", "OPTIONS": {"timeout": 15}}}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

FORM_RENDERER = "django.forms.renderers.TemplatesSetting"

# ---- accounts
AUTH_USER_MODEL = "accounts.User"
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ---- sessions and cookies
SESSION_COOKIE_NAME = "placement_session"
SESSION_COOKIE_AGE = 30 * 60             # signed out after 30 minutes without activity
SESSION_COOKIE_HTTPONLY = True           # page scripts cannot read it
SESSION_COOKIE_SAMESITE = "Lax"          # other websites cannot post with it
SESSION_COOKIE_SECURE = not DEBUG        # HTTPS only on the public website
REMEMBER_ME_AGE = 7 * 24 * 60 * 60       # "Keep me signed in"
CSRF_COOKIE_NAME = "placement_csrf"
CSRF_COOKIE_SECURE = not DEBUG

# ---- uploads
# Images (logos, photos, notices) may be shown on pages. Documents are private: no URL points at them,
# and documents/views.py checks who is asking before sending one.
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "uploads" / "images"
PRIVATE_ROOT = BASE_DIR / "uploads" / "documents"
MAX_IMAGE_MB = 3
MAX_DOCUMENT_MB = 5

# ---- static files
STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STATIC_ROOT.mkdir(exist_ok=True)
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage" if not DEBUG else "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

LANGUAGE_CODE = "en-in"
TIME_ZONE = "Asia/Kolkata"
USE_TZ = True
SECURE_REFERRER_POLICY = "same-origin"
