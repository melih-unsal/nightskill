"""Keeps web pages away from the servers nightskill runs on this computer.

The daemon and the API answer on localhost without a login, and a page open in your browser can send requests there too: a
daemon starts programs, so such a page could have run one. A browser says where a request comes from (`Origin`,
`Sec-Fetch-Site`), and by which name it found the server (`Host`: a page can point its own name at your computer). A request
from another site, or by a name that is not this computer's, is refused. Programs (curl, the tools, an agent) send neither.
"""

from __future__ import annotations

import ipaddress
import os
from typing import Any, Awaitable, Callable
from urllib.parse import urlsplit

OWN_ENDINGS = (".localhost", ".local", ".internal", ".lan", ".home.arpa")


def _name(host: str) -> str:
    try:
        return (urlsplit(f"//{host}").hostname or "").rstrip(".").lower()
    except ValueError:
        return ""


def _allowed() -> set[str]:
    return {n.strip().lower() for n in os.environ.get("NIGHTSKILL_ALLOWED_HOSTS", "").split(",") if n.strip()}


def own_name(host: str, more: set[str] = frozenset()) -> bool:
    """Whether a page of the internet cannot be behind this name: an address, a name without a dot (a container, a computer of
    your network) or one you allowed."""
    name = _name(host)
    if not name:
        return False
    try:
        ipaddress.ip_address(name)
        return True
    except ValueError:
        return "." not in name or name.endswith(OWN_ENDINGS) or name in more | _allowed()


def from_here(headers: dict[str, str], method: str = "GET", more: set[str] = frozenset()) -> bool:
    """Whether a request comes from this computer's own programs and pages."""
    host = headers.get("host", "")
    if host and not own_name(host, more):
        return False
    origin = headers.get("origin")
    if origin is not None:
        name = _name(urlsplit(origin).netloc) if "://" in origin else ""
        try:
            loopback = ipaddress.ip_address(name).is_loopback
        except ValueError:
            loopback = name == "localhost" or name.endswith(".localhost")
        return bool(name) and (loopback or name == _name(host) or name in more | _allowed())
    # An image or a link sends no origin. A link you click opens the page itself, which shows and changes nothing elsewhere.
    return headers.get("sec-fetch-site") != "cross-site" or (method == "GET" and headers.get("sec-fetch-mode") == "navigate")


class LocalOnly:
    """The middleware of the daemon and the API. `more`: names that are allowed besides (the address of the UI)."""

    def __init__(self, app: Callable[..., Awaitable[None]], more: set[str] = frozenset()) -> None:
        self.app, self.more = app, set(more)

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers") or []}
        if from_here(headers, scope.get("method", "GET"), self.more):
            await self.app(scope, receive, send)
        elif scope["type"] == "websocket":
            await receive()
            await send({"type": "websocket.close", "code": 1008})
        else:
            body = (b'{"detail": "refused: this request comes from a web page of another site, or by a name that is not this '
                    b'computer\'s. NIGHTSKILL_ALLOWED_HOSTS allows a name"}')
            await send({"type": "http.response.start", "status": 403,
                        "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
            await send({"type": "http.response.body", "body": body})
