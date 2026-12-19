"""The access agent (agents/access.py) and page access (drivers/page_access.py).

No model is called and no outside site is opened: the graph runs on a fake browser, and the certificate
tests use a local HTTPS site signed through an intermediate CA, as a TLS-inspecting proxy does.
"""

from __future__ import annotations

import datetime as dt
import http.server
import ssl
import threading
from pathlib import Path
from typing import Any

import pytest

from nightskill.agents import access as A
from nightskill.drivers.page_access import classify, issuer_in
from nightskill.models.llm import BudgetExceeded, CallContext

# Rules -------------------------------------------------------------------------------------------


def _status(**kw: Any) -> dict[str, Any]:
    base = {"url": "https://example.org/", "title": "Example", "text": "Welcome to the example app " * 5,
            "http_status": 200, "load_error": "", "frames": ["https://example.org/"], "controls": 12, "overlay": None}
    return {**base, **kw}


@pytest.mark.parametrize("status, kind", [
    (_status(), "ok"),
    (_status(url="chrome-error://chromewebdata/", title="Privacy error",
             load_error="Page.goto: net::ERR_CERT_AUTHORITY_INVALID at https://pypi.org/"), "cert_error"),
    (_status(url="chrome-error://chromewebdata/", title="", load_error="net::ERR_TUNNEL_CONNECTION_FAILED"), "network_error"),
    (_status(title="Just a moment...", text="Performing security verification", http_status=403), "auto_check"),
    (_status(title="Just a moment...", text="sourceforge.net Performing security verification", http_status=403,
             frames=["https://sourceforge.net/",
                     "https://challenges.cloudflare.com/cdn-cgi/challenge-platform/h/g/turnstile/if/ov2/av0"]),
     "auto_check"),
    (_status(title="Shop", text="Please complete the CAPTCHA. I'm not a robot " * 3, controls=2), "ok"),
    (_status(title="429 Too Many Requests", text="Too many requests", http_status=429), "rate_limited"),
    (_status(title="Access denied", text="Access denied. Error 1020", http_status=403), "blocked"),
    (_status(overlay={"text": "We use cookies", "cookie": True, "buttons": [{"name": "Reject all"}]}), "overlay"),
    (_status(text="", controls=0), "unknown"),
    # The app failed to start and says so: WhatsApp Web's card with a Reload button, here in Turkish.
    (_status(title="WhatsApp", text="Beklenmeyen bir hata olu\u015ftu. Yeniden y\u00fckle", controls=1,
             overlay={"text": "Beklenmeyen bir hata olu\u015ftu.", "cookie": False,
                      "buttons": [{"name": "Yeniden y\u00fckle"}]}), "app_error"),
    (_status(title="Slack", text="Something went wrong. Try again", controls=1), "app_error"),
    # An article that mentions an error is the app itself.
    (_status(title="Docs", text="When an unexpected error occurred, the log shows it. " + "More docs here. " * 60),
     "ok"),
])
def test_the_rules_name_what_keeps_the_app_away(status: dict[str, Any], kind: str) -> None:
    assert classify(status)[0] == kind


def test_a_widget_is_named_in_the_reason() -> None:
    _, why = classify(_status(title="Just a moment...", frames=[
        "https://challenges.cloudflare.com/cdn-cgi/challenge-platform/h/g/turnstile/if/ov2/av0"]))
    assert "human check widget" in why


def test_the_explorer_hands_blocked_pages_to_the_access_agent() -> None:
    assert A.looks_blocked("Just a moment...", "https://sourceforge.net/")
    assert A.looks_blocked("Privacy error", "chrome-error://chromewebdata/")
    assert not A.looks_blocked("PyPI · The Python Package Index", "https://pypi.org/")


# The graph on a fake browser ---------------------------------------------------------------------


class FakeBrowser:
    """Pages in order: each fix moves to the next page, as the real browser would after it."""

    def __init__(self, pages: list[dict[str, Any]], advance_on: set[str] | None = None) -> None:
        self.pages, self.i, self.ops = pages, 0, []
        self.advance_on = advance_on

    async def page_status(self) -> dict[str, Any]:
        return self.pages[min(self.i, len(self.pages) - 1)]

    async def page_screenshot(self) -> bytes:
        import io

        from PIL import Image

        buf = io.BytesIO()
        Image.new("RGB", (64, 40), "white").save(buf, format="PNG")
        return buf.getvalue()

    async def page_op(self, op: str, **kw: Any) -> dict[str, Any]:
        self.ops.append((op, kw))
        if self.advance_on is None or op in self.advance_on:
            self.i += 1
        if op == "trust_tls":
            return {"ok": True, "trusted": True, "issuer": "CN=Proxy Issuing CA"}
        if op == "dismiss_overlay":
            return {"ok": False, "error": "no overlay with a close, reject or accept button"}
        return {"ok": True}


def _rt(driver: Any, **kw: Any) -> A.AccessRuntime:
    return A.AccessRuntime(driver=driver, ctx=CallContext(role="access", persist=False), use_vision=False, **kw)


async def test_a_certificate_error_is_fixed_by_trusting_the_environments_ca() -> None:
    drv = FakeBrowser([_status(url="chrome-error://chromewebdata/", title="Privacy error",
                               load_error="net::ERR_CERT_AUTHORITY_INVALID"), _status(title="PyPI")])
    res = await A.ensure_access(_rt(drv))
    assert res["ok"] and res["kind"] == "ok"
    assert [op for op, _ in drv.ops] == ["trust_tls"]


async def test_a_certificate_nobody_trusts_stays_refused() -> None:
    class Untrusted(FakeBrowser):
        async def page_op(self, op: str, **kw: Any) -> dict[str, Any]:
            self.ops.append((op, kw))
            return {"ok": False, "trusted": False, "issuer": "CN=Evil", "error": "no trusted CA signed this certificate"}

    drv = Untrusted([_status(url="chrome-error://chromewebdata/", load_error="net::ERR_CERT_AUTHORITY_INVALID")])
    res = await A.ensure_access(_rt(drv))
    assert not res["ok"] and res["kind"] == "cert_error"
    assert "never turned off" in res["note"]


async def test_a_bot_check_that_passes_by_itself_is_waited_for() -> None:
    check = _status(title="Just a moment...", text="Checking your browser", http_status=403)
    drv = FakeBrowser([check, check, _status()])
    res = await A.ensure_access(_rt(drv))
    assert res["ok"]
    assert [op for op, _ in drv.ops] == ["wait", "wait"]


async def test_a_bot_check_that_stays_does_not_stop_the_run() -> None:
    check = _status(title="Just a moment...", text="Checking your browser", http_status=403)
    drv = FakeBrowser([check], advance_on=set())
    res = await A.ensure_access(_rt(drv))
    assert res["ok"] and "explorer goes on" in res["note"]


async def test_a_check_widget_that_stays_does_not_stop_the_run() -> None:
    widget = _status(title="Just a moment...", text="Performing security verification", http_status=403,
                     frames=["https://challenges.cloudflare.com/cdn-cgi/challenge-platform/h/b/turnstile/if/ov2"])
    drv = FakeBrowser([widget], advance_on=set())
    res = await A.ensure_access(_rt(drv))
    assert res["ok"] and "explorer ticks it" in res["note"]
    # A box a person ticks does not pass by itself: no waiting, no reload. The CAPTCHA solver looked (a read
    # of the page, no click) and found nothing it can answer on this fake page.
    assert [op for op, _ in drv.ops] == ["captcha_find"]


async def test_rate_limits_back_off_and_reload(monkeypatch) -> None:
    monkeypatch.setattr(A, "BACKOFF", (0, 0))
    limited = _status(title="429 Too Many Requests", text="Too many requests", http_status=429)
    drv = FakeBrowser([limited, limited, limited, limited, _status()])
    res = await A.ensure_access(_rt(drv))
    assert res["ok"]
    assert [op for op, _ in drv.ops] == ["wait", "reload", "wait", "reload"]


def _app_error() -> dict[str, Any]:
    return _status(title="WhatsApp", text="Beklenmeyen bir hata olu\u015ftu. Yeniden y\u00fckle", controls=1,
                   overlay={"text": "Beklenmeyen bir hata olu\u015ftu.", "cookie": False,
                            "buttons": [{"name": "Yeniden y\u00fckle"}]})


async def test_an_app_that_shows_an_error_is_reloaded_never_clicked_and_then_given_up(monkeypatch) -> None:
    monkeypatch.setattr(A, "APP_ERROR_RELOADS", (0, 0))
    drv = FakeBrowser([_app_error()] * 5)
    res = await A.ensure_access(_rt(drv))
    assert not res["ok"] and res["kind"] == "app_error"
    assert "reloading did not help" in res["note"]
    # A button on an error card in your own account may do more than close it: only reloads.
    assert [op for op, _ in drv.ops] == ["wait", "reload", "wait", "reload"]


async def test_an_app_error_that_a_reload_fixes_goes_on(monkeypatch) -> None:
    monkeypatch.setattr(A, "APP_ERROR_RELOADS", (0, 0))
    drv = FakeBrowser([_app_error(), _status(), _status()])
    res = await A.ensure_access(_rt(drv))
    assert res["ok"]
    assert [op for op, _ in drv.ops] == ["wait", "reload"]


async def test_an_overlay_the_rules_cannot_close_does_not_stop_the_run() -> None:
    cookie = _status(overlay={"text": "We value your privacy", "cookie": True, "buttons": []})
    drv = FakeBrowser([cookie], advance_on=set())
    res = await A.ensure_access(_rt(drv))
    assert res["ok"] and "overlay" in res["note"]


async def test_the_vision_model_closes_an_overlay_at_the_point_it_saw(monkeypatch) -> None:
    calls: list[str] = []

    async def fake_invoke(ctx, messages, schema=None, **kw):  # noqa: ANN001, ANN003
        from langchain_core.messages import AIMessage

        calls.append(ctx.role)
        msg = AIMessage(content="")
        msg.response_metadata["nightskill"] = {"cost_usd": 0.0003}
        if len(calls) == 1:
            return msg, A.AccessVerdict(kind="overlay", usable=False, summary="cookie wall", close_x=32, close_y=20)
        return msg, A.AccessVerdict(kind="ok", usable=True, summary="the app")

    monkeypatch.setattr(A, "invoke", fake_invoke)
    cookie = _status(overlay={"text": "We value your privacy", "cookie": True, "buttons": []})
    drv = FakeBrowser([cookie, _status()], advance_on={"click_point"})
    rt = _rt(drv)
    rt.use_vision = True
    res = await A.ensure_access(rt)
    assert res["ok"] and calls == ["access", "access"]
    assert ("click_point", {"x": 32, "y": 20}) in drv.ops  # the 64x40 shot is not resized: same pixels
    assert res["cost_usd"] == pytest.approx(0.0006)


async def test_a_model_that_cannot_see_does_not_stop_the_run(monkeypatch) -> None:
    calls: list[str] = []

    async def text_only(ctx, messages, schema=None, **kw):  # noqa: ANN001, ANN003
        calls.append(ctx.role)
        raise RuntimeError("Error code: 500 - image input is not supported")

    monkeypatch.setattr(A, "invoke", text_only)
    rt = _rt(FakeBrowser([_status()]))
    rt.use_vision = True
    res = await A.ensure_access(rt)
    assert res["ok"] and calls == ["access"]  # one try, then the rules' verdict stands
    assert rt.use_vision is False


def test_a_local_provider_answers_the_access_look_with_its_vision_model(monkeypatch) -> None:
    from nightskill.models import router as M
    from nightskill.models.router import ModelRouter

    monkeypatch.setattr(M, "_endpoint_reachable", lambda url: (True, "reachable"))  # no Ollama needed
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434/v1")
    monkeypatch.setenv("NIGHTSKILL_ROLE_ACCESS", "OLLAMA.SMALL")
    r = ModelRouter()
    assert r.resolve("access").model_id == r.providers["ollama"]["vision_model"]


async def test_the_model_is_not_called_beyond_the_budget(monkeypatch) -> None:
    async def never(*a, **k):  # noqa: ANN002, ANN003
        raise AssertionError("no model call expected")

    monkeypatch.setattr(A, "invoke", never)
    drv = FakeBrowser([_status(text="", controls=0), _status()])
    rt = _rt(drv, max_usd=0.0)
    rt.use_vision = True
    assert (await A.ensure_access(rt))["ok"]


def test_the_spend_ledger_refuses_to_pass_its_limit(tmp_path: Path) -> None:
    led = A.SpendLedger(tmp_path / "spend.json", limit_usd=0.001)
    led.check(0.0005)
    assert led.add(0.0008) == pytest.approx(0.0008)
    with pytest.raises(BudgetExceeded):
        led.check(0.0005)


async def test_a_driver_without_page_access_is_left_alone() -> None:
    class Desktop:
        pass

    assert (await A.ensure_access(_rt(Desktop())))["skipped"]


# Certificates through an intermediate CA ---------------------------------------------------------

cryptography = pytest.importorskip("cryptography")
from cryptography import x509  # noqa: E402
from cryptography.hazmat.primitives import hashes, serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402
from cryptography.x509.oid import NameOID  # noqa: E402


def _cert(cn: str, key, issuer_cn: str, issuer_key, ca: bool, sans: list[str] | None = None):  # noqa: ANN001, ANN202
    now = dt.datetime.now(dt.timezone.utc)
    b = (x509.CertificateBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)]))
         .issuer_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, issuer_cn)])).public_key(key.public_key())
         .serial_number(x509.random_serial_number()).not_valid_before(now - dt.timedelta(days=1))
         .not_valid_after(now + dt.timedelta(days=30))
         .add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True))
    b = b.add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
    b = b.add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(issuer_key.public_key()), critical=False)
    if not ca:
        b = b.add_extension(x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
    if ca:
        b = b.add_extension(x509.KeyUsage(digital_signature=True, key_cert_sign=True, crl_sign=True, content_commitment=False,
                                          key_encipherment=False, data_encipherment=False, key_agreement=False,
                                          encipher_only=False, decipher_only=False), critical=True)
    if sans:
        b = b.add_extension(x509.SubjectAlternativeName([x509.DNSName(s) for s in sans]), critical=False)
    return b.sign(issuer_key, hashes.SHA256())


def _pem(c) -> str:  # noqa: ANN001
    return c.public_bytes(serialization.Encoding.PEM).decode()


@pytest.fixture
def chained_site(tmp_path: Path):
    """An HTTPS site whose leaf an intermediate CA signed; only the root is in the environment's bundle.
    This is how the sandbox egress proxy signs pypi.org ("... Issuing CA" under "... Egress Gateway CA")."""
    rk, ik, lk = (ec.generate_private_key(ec.SECP256R1()) for _ in range(3))
    root = _cert("Test Proxy Root CA", rk, "Test Proxy Root CA", rk, ca=True)
    inter = _cert("Test Proxy Issuing CA", ik, "Test Proxy Root CA", rk, ca=True)
    leaf = _cert("localhost", lk, "Test Proxy Issuing CA", ik, ca=False, sans=["localhost"])
    (tmp_path / "chain.pem").write_text(_pem(leaf) + _pem(inter))
    (tmp_path / "leaf.key").write_bytes(lk.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                         serialization.NoEncryption()))
    (tmp_path / "bundle.pem").write_text(_pem(root))

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            body = b"<title>Package index</title><p>the app</p>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):  # noqa: ANN002
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(tmp_path / "chain.pem", tmp_path / "leaf.key")
    server.socket = ctx.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield {"port": server.server_address[1], "root": root, "inter": inter, "leaf": leaf, "bundle": tmp_path / "bundle.pem"}
    server.shutdown()


def test_the_chain_is_followed_up_to_the_ca_of_the_bundle(chained_site) -> None:
    der = [c.public_bytes(serialization.Encoding.DER) for c in (chained_site["leaf"], chained_site["inter"])]
    assert issuer_in(der, [chained_site["bundle"]]).strip() == _pem(chained_site["root"]).strip()
    assert issuer_in(der[:1], [chained_site["bundle"]]) is None  # the leaf alone does not reach the root


def test_tls_diagnose_finds_the_anchor_and_refuses_strangers(chained_site, monkeypatch, tmp_path: Path) -> None:
    from nightskill.drivers import page_access as P

    monkeypatch.setenv("NO_PROXY", "localhost,127.0.0.1")
    monkeypatch.setattr(P, "trust_bundles", lambda: [chained_site["bundle"]])
    d = P.tls_diagnose("localhost", chained_site["port"])
    assert d["env_trusts"] and "Test Proxy Root CA" in d["anchor"], d

    other = tmp_path / "other.pem"
    k = ec.generate_private_key(ec.SECP256R1())
    other.write_text(_pem(_cert("Unrelated CA", k, "Unrelated CA", k, ca=True)))
    monkeypatch.setattr(P, "trust_bundles", lambda: [other])
    d = P.tls_diagnose("localhost", chained_site["port"])
    assert not d["env_trusts"] and d["issuer_pem"] is None and "no trusted CA" in d["error"]
    assert not P.trust_issuer("localhost", tmp_path, chained_site["port"])["trusted"]


@pytest.mark.skipif(not __import__("shutil").which("certutil"), reason="certutil (libnss3-tools) not installed")
async def test_the_browser_opens_the_site_after_the_agent_trusts_its_anchor(chained_site, monkeypatch, tmp_path: Path) -> None:
    """A real Chromium with a fresh profile: certificate error first, then the access agent's fix."""
    from playwright.async_api._generated import BrowserType

    from nightskill.drivers import browser as B
    from nightskill.drivers import page_access as P

    real_launch = BrowserType.launch

    async def isolated(self, **kwargs):  # noqa: ANN001, ANN003
        kwargs["headless"] = True
        kwargs["env"] = {**__import__("os").environ, "HOME": str(tmp_path)}
        kwargs.setdefault("args", []).append("--no-proxy-server")
        return await real_launch(self, **kwargs)

    monkeypatch.setattr(BrowserType, "launch", isolated)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("NO_PROXY", "localhost,127.0.0.1")
    monkeypatch.setattr(B, "_CA_TRUSTED", True)  # no bundle trust at start: the agent must find the fix
    monkeypatch.setattr(P, "trust_bundles", lambda: [chained_site["bundle"]])
    d = B.BrowserDriver()
    try:
        await d.launch({"name": "index", "kind": "web", "url": f"https://localhost:{chained_site['port']}/"})
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"chromium not available: {exc}")
    try:
        assert "ERR_CERT_AUTHORITY_INVALID" in d.load_error
        res = await A.ensure_access(_rt(d))
        assert res["ok"], res
        assert (await d.page_status())["title"] == "Package index"
    finally:
        await d.close()


def test_the_chain_the_browser_got_is_checked_with_its_host_name(chained_site, monkeypatch) -> None:
    """Behind a local proxy, the browser's signer can differ from this process's: the browser's chain decides."""
    from nightskill.drivers import page_access as P

    monkeypatch.setattr(P, "trust_bundles", lambda: [chained_site["bundle"]])
    der = [c.public_bytes(serialization.Encoding.DER) for c in (chained_site["leaf"], chained_site["inter"])]
    ok = P.tls_diagnose("localhost", chain=der)
    assert ok["env_trusts"] and ok["source"] == "browser" and "Test Proxy Root CA" in ok["anchor"]
    other_host = P.tls_diagnose("pypi.org", chain=der)  # a certificate for localhost does not vouch for pypi.org
    assert not other_host["env_trusts"] and other_host["issuer_pem"] is None
    assert not P.tls_diagnose("localhost", chain=der[:1])["env_trusts"]  # the intermediate is missing


async def test_a_human_check_is_left_to_the_explorer_agents(monkeypatch) -> None:
    async def fake_invoke(ctx, messages, schema=None, **kw):  # noqa: ANN001, ANN003
        from langchain_core.messages import AIMessage

        msg = AIMessage(content="")
        msg.response_metadata["nightskill"] = {"cost_usd": 0.0}
        return msg, A.AccessVerdict(kind="human_check", usable=False, summary="I am human box")

    monkeypatch.setattr(A, "invoke", fake_invoke)
    drv = FakeBrowser([_status(title="Notes", text="Verify you are human " * 3)], advance_on=set())
    rt = _rt(drv)
    rt.use_vision = True
    res = await A.ensure_access(rt)
    assert res["ok"] and "explorer agents" in res["note"]
    # No wait, no click: the page goes straight on (the CAPTCHA solver only read the page and found nothing).
    assert [op for op, _ in drv.ops] == ["captcha_find"]
