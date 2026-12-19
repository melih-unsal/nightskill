"""Example web apps that ship inside nightskill, served on 127.0.0.1 when their Compose host is not here.

config/apps.yaml names the example task list `http://todoapp/`: a host only the Compose network resolves (nginx
serves docker/todoapp there). Installed with pip there is no such host, so the browser driver opens the same page
from this machine instead, served by the process that drives the browser: `learn todo --lite` learns it, and the
learned tools reach it later through `nightskill daemon --web-only`, which serves it again. In the sandbox
container (`learn --sandbox`) the driver runs inside the container, so the page is served there, where its
browser can reach it; the host's 127.0.0.1 is not the container's.
"""

from __future__ import annotations

import functools
import os
import socket
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, urlunparse

HERE = Path(__file__).resolve().parent
# The Compose host of each bundled page -> its folder name (docker/<name> in a checkout, _pages/<name> installed).
PAGES = {"todoapp": "todoapp"}
DEFAULT_PORTS = {"todoapp": 8097}
_servers: dict[str, ThreadingHTTPServer] = {}
_lock = threading.Lock()


class BundledPageError(RuntimeError):
    pass


def page_dir(name: str) -> Path | None:
    """The folder with the page's index.html: in the installed package (the wheel, the sandbox container) or the
    checkout's docker/ folder."""
    for d in (HERE / "_pages" / name, HERE.parent.parent / "docker" / name):
        if (d / "index.html").is_file():
            return d
    return None


def port(name: str) -> int:
    return int(os.environ.get(f"NIGHTSKILL_{name.upper()}_PORT") or DEFAULT_PORTS.get(name, 8097))


def resolves(host: str) -> bool:
    try:
        socket.getaddrinfo(host, None)
    except OSError:
        return False
    return True


class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        pass


def _serves_page(p: int, d: Path) -> bool:
    """Whether what listens on 127.0.0.1:p is this page (another nightskill process serves it already)."""
    import httpx

    try:
        r = httpx.get(f"http://127.0.0.1:{p}/", timeout=3)
    except httpx.HTTPError:
        return False
    return r.status_code == 200 and r.text == (d / "index.html").read_text()


def serve(name: str) -> str:
    """Serve the bundled page `name` on 127.0.0.1 (once per process) and return its URL."""
    d = page_dir(name)
    if d is None:
        raise BundledPageError(f"the example page {name!r} is missing from this install",
                               'reinstall nightskill (pip install -U "nightskill[lite]")')
    p = port(name)
    url = f"http://127.0.0.1:{p}/"
    with _lock:
        if name in _servers:
            return url
        try:
            server = ThreadingHTTPServer(("127.0.0.1", p), functools.partial(_Quiet, directory=str(d)))
        except OSError as exc:
            if _serves_page(p, d):
                return url
            raise BundledPageError(f"port {p} for the example page {name!r} is in use ({exc.strerror})",
                                   f"stop what runs there, or set NIGHTSKILL_{name.upper()}_PORT") from exc
        threading.Thread(target=server.serve_forever, daemon=True, name=f"page-{name}").start()
        _servers[name] = server
    return url


def local_url(url: str) -> str:
    """The URL to open for `url`: a bundled page's Compose host that does not resolve here becomes the page
    served on 127.0.0.1, with the same path. Any other URL is returned as it is."""
    parsed = urlparse(url or "")
    host = (parsed.hostname or "").lower()
    if host not in PAGES or resolves(host):
        return url
    base = urlparse(serve(PAGES[host]))
    return urlunparse(parsed._replace(scheme=base.scheme, netloc=base.netloc))


def same_page(url: str) -> str:
    """`url` with the address of a bundled page put back to its Compose host: `http://127.0.0.1:8097/` is the app
    `http://todoapp/`, not another site the agent was sent to."""
    parsed = urlparse(url or "")
    for host, name in PAGES.items():
        if parsed.netloc == f"127.0.0.1:{port(name)}":
            return urlunparse(parsed._replace(netloc=host))
    return url


def stop_all() -> None:
    with _lock:
        for server in _servers.values():
            server.shutdown()
            server.server_close()
        _servers.clear()
