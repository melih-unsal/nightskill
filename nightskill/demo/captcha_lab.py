"""A small site behind a text CAPTCHA, to test the CAPTCHA solver end to end without any outside service.

    python -m nightskill.demo.captcha_lab --port 8093

`/` is a "prove you are human" gate: a distorted code drawn with Pillow, a field and a Continue button. The
server checks the answer (case is ignored): a right one opens `/members`, a wrong one shows a new picture
and "Wrong code". `/signup` holds the same CAPTCHA inside a form with other fields, where the solver only
fills the CAPTCHA's field and leaves the form to the agent. Nothing is stored outside the process.
"""

from __future__ import annotations

import argparse
import html
import io
import math
import random
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

ALPHABET = "ABCDEFHJKMNPRSTUVWXYZ2345678"  # no 0/O, 1/I/L, 9/g: a person cannot tell them apart either

STYLE = """body{font-family:system-ui,sans-serif;background:#0f172a;color:#e2e8f0;display:flex;justify-content:center;padding-top:70px}
.card{background:#1e293b;border-radius:14px;padding:28px 34px;width:420px;box-shadow:0 10px 30px rgba(0,0,0,.4)}
h1{font-size:22px;margin:0 0 6px}p{color:#94a3b8;margin:0 0 18px}img{border-radius:8px;display:block;margin-bottom:12px}
input{width:100%;box-sizing:border-box;padding:10px;border-radius:8px;border:1px solid #475569;background:#0f172a;color:#e2e8f0;font-size:16px;margin-bottom:12px}
button{background:#3b37c4;color:#fff;border:0;border-radius:8px;padding:10px 18px;font-size:15px;cursor:pointer}
.err{color:#f87171}.ok{color:#34d399;font-size:20px}label{display:block;font-size:13px;color:#94a3b8;margin-bottom:4px}"""


def make_code(rng: random.Random, n: int = 5) -> str:
    return "".join(rng.choice(ALPHABET) for _ in range(n))


def draw(code: str, rng: random.Random, size: tuple[int, int] = (260, 84)) -> bytes:
    """A CAPTCHA picture: rotated letters on a noisy background, crossed by lines."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    w, h = size
    img = Image.new("RGB", size, (rng.randint(225, 250), rng.randint(225, 250), rng.randint(215, 245)))
    d = ImageDraw.Draw(img)
    for _ in range(700):
        d.point((rng.randrange(w), rng.randrange(h)), fill=tuple(rng.randint(120, 210) for _ in range(3)))
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 42)
    except OSError:
        font = ImageFont.load_default(size=42)
    step = (w - 40) / len(code)
    for i, ch in enumerate(code):
        glyph = Image.new("RGBA", (80, 90), (0, 0, 0, 0))
        ImageDraw.Draw(glyph).text((16, 14), ch, font=font, fill=(rng.randint(20, 90), rng.randint(20, 90), rng.randint(60, 140), 255))
        glyph = glyph.rotate(rng.uniform(-25, 25), resample=Image.BICUBIC, expand=False)
        img.paste(glyph, (int(i * step + rng.uniform(-3, 3)), int(rng.uniform(-10, 0))), glyph)
    for _ in range(2):  # lines across the letters: noise a person reads through
        amp, period, phase = rng.uniform(6, 16), rng.uniform(18, 34), rng.uniform(0, 6)
        pts = [(x, h / 2 + math.sin(x / period + phase) * amp) for x in range(0, w + 6, 6)]
        d.line(pts, fill=tuple(rng.randint(60, 140) for _ in range(3)), width=2)
    img = img.filter(ImageFilter.SMOOTH)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class Lab:
    """The state of the site: the code each visitor must type, and what happened."""

    def __init__(self, seed: int | None = None) -> None:
        self.rng = random.Random(seed)
        self.codes: dict[str, str] = {}
        self.pictures: dict[str, bytes] = {}
        self.log: list[dict[str, Any]] = []
        self.lock = threading.Lock()

    def new(self) -> str:
        with self.lock:
            cid = secrets.token_hex(6)
            code = make_code(self.rng)
            self.codes[cid] = code
            self.pictures[cid] = draw(code, self.rng)
            return cid

    def check(self, cid: str, answer: str) -> bool:
        with self.lock:
            code = self.codes.pop(cid, None)
            self.pictures.pop(cid, None)
        ok = code is not None and answer.strip().upper().replace(" ", "") == code
        self.log.append({"answer": answer, "code": code, "ok": ok})
        return ok


def _page(title: str, body: str) -> bytes:
    return (f"<!doctype html><html><head><meta charset=utf-8><title>{html.escape(title)}</title><style>{STYLE}</style></head>"
            f"<body><div class=card>{body}</div></body></html>").encode()


def _gate(cid: str, error: str = "") -> bytes:
    err = f"<p class=err>{html.escape(error)}</p>" if error else ""
    return _page("Verify you are human", f"""<h1>Members area</h1><p>Prove you are human to continue.</p>{err}
<form method=post action=/verify><img id=captcha-image src="/captcha/{cid}.png" width=260 height=84 alt="CAPTCHA">
<input type=hidden name=cid value="{cid}"><input id=captcha-answer name=captcha placeholder="Type the code you see" autocomplete=off>
<button type=submit>Continue</button></form>""")


def _signup(cid: str) -> bytes:
    return _page("Sign up", f"""<h1>Sign up</h1><p>Create an account.</p>
<form method=post action=/signup><label>Name</label><input name=name><label>Email</label><input name=email type=email>
<label>Security code</label><img class=captcha-img src="/captcha/{cid}.png" width=260 height=84 alt="security code">
<input type=hidden name=cid value="{cid}"><input name=captcha_code placeholder="Code from the picture" autocomplete=off>
<button type=submit>Create account</button></form>""")


def make_handler(lab: Lab) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a: Any) -> None:  # quiet
            pass

        def _send(self, body: bytes, ctype: str = "text/html; charset=utf-8", code: int = 200) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path.startswith("/captcha/") and path.endswith(".png"):
                png = lab.pictures.get(path[len("/captcha/"):-4])
                return self._send(png, "image/png") if png else self._send(b"gone", "text/plain", 404)
            if path == "/signup":
                return self._send(_signup(lab.new()))
            if path == "/members":
                return self._send(_page("Members", "<h1 class=ok>Verified: welcome in</h1><p>The CAPTCHA was answered right.</p>"))
            if path not in ("/", "/index.html"):
                return self._send(b"not found", "text/plain", 404)  # a favicon must not make a new code
            return self._send(_gate(lab.new()))

        def do_POST(self) -> None:  # noqa: N802
            n = int(self.headers.get("Content-Length") or 0)
            form = {k: v[0] for k, v in parse_qs(self.rfile.read(n).decode()).items()}
            if urlparse(self.path).path == "/verify":
                if lab.check(form.get("cid", ""), form.get("captcha", "")):
                    self.send_response(303)
                    self.send_header("Location", "/members")
                    self.end_headers()
                    return
                return self._send(_gate(lab.new(), "Wrong code, try again."))
            ok = lab.check(form.get("cid", ""), form.get("captcha_code", ""))
            return self._send(_page("Sign up", f"<h1 class={'ok' if ok else 'err'}>{'Account created' if ok else 'Wrong code'}</h1>"))

    return Handler


def serve(port: int = 0, host: str = "127.0.0.1", seed: int | None = None) -> tuple[ThreadingHTTPServer, Lab]:
    """Start the site in a thread. Returns (server, lab); server.server_address has the port."""
    lab = Lab(seed)
    srv = ThreadingHTTPServer((host, port), make_handler(lab))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, lab


def main() -> None:  # pragma: no cover
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8093)
    ap.add_argument("--host", default="127.0.0.1")
    a = ap.parse_args()
    srv, _ = serve(a.port, a.host)
    print(f"CAPTCHA lab on http://{a.host}:{srv.server_address[1]}/  (Ctrl-C stops it)")
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        srv.shutdown()


if __name__ == "__main__":  # pragma: no cover
    main()
