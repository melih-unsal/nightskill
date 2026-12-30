"""Settings of the Acme CRM example. Every browser session works on its own copy of the seed database (see
crm/sessiondb.py), so agents and tests that run at the same time never see each other's changes."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SECRET_KEY = "nightskill-example-not-secret"
DEBUG = False
ALLOWED_HOSTS = ["*"]
ROOT_URLCONF = "urls"
INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles", "crm",
]
MIDDLEWARE = [
    "crm.sessiondb.SessionDatabaseMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "crm.sessiondb.DemoUserMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates", "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request", "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages"]},
}]
SEED_DB = Path(os.environ.get("ACME_SEED_DB", BASE_DIR / "seed.sqlite3"))
SESSION_DIR = Path(os.environ.get("ACME_SESSION_DIR", "/tmp/acme-crm-sessions"))
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": SEED_DB}}
DATABASE_ROUTERS = ["crm.sessiondb.SessionRouter"]
STATIC_URL = "static/"
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
# The reason of a server error goes to the log: with DEBUG off, Django would only mail it
LOGGING = {"version": 1, "disable_existing_loggers": False, "handlers": {"console": {"class": "logging.StreamHandler"}},
           "loggers": {"django.request": {"handlers": ["console"], "level": "ERROR"}}}
