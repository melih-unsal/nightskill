"""One database per browser: the first request without our cookie gets a fresh copy of the seed database.

nightskill resets a web app by opening a new browser context (no cookies), so this gives every test and every
parallel agent its own clean CRM, like a desktop app that is started fresh.
"""
import shutil
import threading
import uuid

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connections

COOKIE = "acme_db"
_local = threading.local()


def _alias(sid: str) -> str:
    alias = f"s_{sid}"
    if alias not in connections.databases:
        path = settings.SESSION_DIR / f"{sid}.sqlite3"
        if not path.exists():
            settings.SESSION_DIR.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(settings.SEED_DB, path)
        connections.databases[alias] = {**connections.databases["default"], "NAME": path}
    return alias


class SessionRouter:
    def db_for_read(self, model, **hints):  # noqa: ANN001, ANN201, ARG002
        return getattr(_local, "alias", None)

    db_for_write = db_for_read

    def allow_relation(self, *args, **hints):  # noqa: ANN002, ANN201, ARG002
        return True


class SessionDatabaseMiddleware:
    def __init__(self, get_response):  # noqa: ANN001
        self.get_response = get_response

    def __call__(self, request):  # noqa: ANN001, ANN204
        sid = request.COOKIES.get(COOKIE, "")
        new = not (sid.isalnum() and len(sid) == 32)
        if new:
            sid = uuid.uuid4().hex
        _local.alias = _alias(sid)
        try:
            response = self.get_response(request)
        finally:
            _local.alias = None
        if new:
            response.set_cookie(COOKIE, sid, httponly=True, samesite="Lax")
        return response


class DemoUserMiddleware:
    """Signed in as the demo staff user: the example is about the panel, not about its login form."""

    def __init__(self, get_response):  # noqa: ANN001
        self.get_response = get_response

    def __call__(self, request):  # noqa: ANN001, ANN204
        request.user = get_user_model().objects.get(username="demo")
        return self.get_response(request)
