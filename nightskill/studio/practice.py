"""A made-up customer list on this computer, to try teaching without breaking anything. The list is forgotten when the app closes."""

from __future__ import annotations

import html
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

PORT = 47811
HOST = f"practice.localhost:{PORT}"  # a browser finds every name that ends in .localhost on this computer
URL = f"http://{HOST}/"
_lock = threading.Lock()
_server: ThreadingHTTPServer | None = None

WORDS = {
    "en": {"title": "Customers", "new": "New customer", "name": "Name", "email": "Email", "city": "City", "kind": "Status", "kinds": ["New", "Regular", "VIP"], "save": "Save", "added": "was added",
           "about": "A page to practise on. The people are made up, and it is only on this computer.", "need": "The name is missing"},
    "tr": {"title": "M\u00fc\u015fteriler", "new": "Yeni m\u00fc\u015fteri", "name": "Ad soyad", "email": "E-posta", "city": "\u015eehir", "kind": "Durum", "kinds": ["Yeni", "D\u00fczenli", "VIP"], "save": "Kaydet", "added": "eklendi",
           "about": "Al\u0131\u015ft\u0131rma sayfas\u0131. Ki\u015filer uydurma ve sayfa yaln\u0131zca bu bilgisayarda.", "need": "Ad soyad eksik"},
}
STYLE = """body{font:17px/1.5 system-ui,sans-serif;margin:0;background:#f4f3f9;color:#1b1a2b}main{max-width:720px;margin:0 auto;padding:36px 24px}h1{margin:0}
a.b,button{display:inline-block;background:#3b37c4;color:#fff;border:0;border-radius:10px;padding:12px 22px;font:inherit;font-weight:600;text-decoration:none;cursor:pointer}
form{display:grid;gap:14px;background:#fff;border-radius:16px;padding:24px}label{display:grid;gap:4px;font-weight:600}input,select{font:inherit;padding:10px;border:1.5px solid #cfcde0;border-radius:9px}
table{width:100%;border-collapse:collapse;background:#fff;margin-top:20px}td,th{text-align:left;padding:11px 14px;border-bottom:1px solid #e4e2ee}.ok{background:#e3f6ee;padding:12px 16px;border-radius:10px}.no{background:#fdeceb;padding:12px 16px;border-radius:10px}"""


class _Page(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.headers.get("Host") != HOST:
            return self.send_error(404)
        where = urlparse(self.path)
        lang, ask = "tr" if where.path.startswith("/tr") else "en", parse_qs(where.query)
        w, e = WORDS[lang], html.escape
        if where.path.endswith("/new"):
            kinds = "".join(f"<option>{e(k)}</option>" for k in w["kinds"])
            problem = f'<p class="no">{e(w["need"])}</p>' if "need" in ask else ""
            body = (f'<h1>{w["new"]}</h1>{problem}<form method="post" action="/{lang}/customers"><label>{w["name"]}<input name="name"></label><label>{w["email"]}<input name="email"></label>'
                    f'<label>{w["city"]}<input name="city"></label><label>{w["kind"]}<select name="kind">{kinds}</select></label><p><button>{w["save"]}</button></p></form>')
        else:
            rows = "".join("<tr>" + "".join(f"<td>{e(w['kinds'][c] if isinstance(c, int) else c)}</td>" for c in r) + "</tr>" for r in reversed(self.server.people[-50:]))  # type: ignore[attr-defined]
            added = f'<p class="ok" role="status">{e(ask["added"][0])} {w["added"]}</p>' if ask.get("added") else ""
            body = (f'<h1>{w["title"]}</h1><p>{w["about"]}</p>{added}<a class="b" href="/{lang}/customers/new">{w["new"]}</a>'
                    f'<table><tr><th>{w["name"]}</th><th>{w["email"]}</th><th>{w["city"]}</th><th>{w["kind"]}</th></tr>{rows}</table>')
        self._send(200, f'<!doctype html><html lang="{lang}"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{w["title"]}</title><style>{STYLE}</style><main>{body}</main></html>')

    def do_POST(self) -> None:
        origin = self.headers.get("Origin")
        if self.headers.get("Host") != HOST or origin not in (None, f"http://{HOST}"):
            return self.send_error(403)
        from urllib.parse import quote

        form = parse_qs(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 20_000)).decode("utf-8", "replace"))
        person = [form.get(k, [""])[0].strip()[:200] for k in ("name", "email", "city", "kind")]
        lang = "tr" if self.path.startswith("/tr") else "en"
        if not person[0]:
            return self._send(303, "", f"/{lang}/customers/new?need")
        self.server.people.append(person)  # type: ignore[attr-defined]
        self._send(303, "", f"/{lang}/customers?added={quote(person[0])}")

    def _send(self, code: int, text: str, to: str = "") -> None:
        data = text.encode()
        self.send_response(code)
        if to:
            self.send_header("Location", to)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_: object) -> None:
        pass


def ensure() -> bool:
    """The page is there: this process shows it, or another nightskill on this computer already does."""
    global _server
    with _lock:
        if _server:
            return True
        try:
            _server = ThreadingHTTPServer(("127.0.0.1", PORT), _Page)
        except OSError:
            return False
        _server.daemon_threads = True
        _server.people = [["Ada Park", "ada@example.com", "Izmir", 2], ["Bo Lee", "bo@example.com", "Oslo", 0]]  # type: ignore[attr-defined]
        threading.Thread(target=_server.serve_forever, daemon=True).start()
        return True


def address(language: str) -> str:
    return f"{URL}{'tr' if language == 'tr' else 'en'}/customers"


def wanted(text: str) -> None:
    """Shows the page when an address or a job is about it."""
    if HOST in text:
        ensure()
