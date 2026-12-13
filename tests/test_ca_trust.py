"""Real tests of the CA trust module: a local HTTPS server signed by a private CA and a real Chromium."""

from __future__ import annotations

import datetime as dt
import http.server
import ipaddress
import ssl
import threading
from pathlib import Path

import pytest

pytest.importorskip("cryptography")
from cryptography import x509  # noqa: E402
from cryptography.hazmat.primitives import hashes, serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402
from cryptography.x509.oid import NameOID  # noqa: E402

from nightskill.sandbox import trust  # noqa: E402

pytestmark = pytest.mark.skipif(not trust.shutil.which("certutil"), reason="certutil (libnss3-tools) not installed")


def _name(cn: str) -> x509.Name:
    return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)])


def _ca(cn: str) -> tuple[ec.EllipticCurvePrivateKey, x509.Certificate]:
    key = ec.generate_private_key(ec.SECP256R1())
    now = dt.datetime.now(dt.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(_name(cn)).issuer_name(_name(cn)).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - dt.timedelta(days=1))
            .not_valid_after(now + dt.timedelta(days=30))
            .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
            .add_extension(x509.KeyUsage(digital_signature=True, key_cert_sign=True, crl_sign=True, content_commitment=False,
                                         key_encipherment=False, data_encipherment=False, key_agreement=False,
                                         encipher_only=False, decipher_only=False), critical=True)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
            .sign(key, hashes.SHA256()))
    return key, cert


def _leaf(ca_key, ca_cert) -> tuple[ec.EllipticCurvePrivateKey, x509.Certificate]:  # noqa: ANN001
    key = ec.generate_private_key(ec.SECP256R1())
    now = dt.datetime.now(dt.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(_name("localhost")).issuer_name(ca_cert.subject)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - dt.timedelta(days=1)).not_valid_after(now + dt.timedelta(days=30))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost"),
                                                        x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]), critical=False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), critical=False)
            .sign(ca_key, hashes.SHA256()))
    return key, cert


def _pem(cert: x509.Certificate) -> str:
    return cert.public_bytes(serialization.Encoding.PEM).decode()


@pytest.fixture
def proxy_site(tmp_path: Path):
    """An HTTPS site re-signed by a private 'proxy' CA, as a TLS-inspecting proxy does."""
    ca_key, ca_cert = _ca("Test inspecting proxy CA")
    key, cert = _leaf(ca_key, ca_cert)
    (tmp_path / "leaf.pem").write_text(_pem(cert))
    (tmp_path / "leaf.key").write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                          serialization.NoEncryption()))
    bundle = tmp_path / "bundle.pem"
    bundle.write_text(_pem(ca_cert))

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            body = b"<title>Behind the proxy</title><p>verified</p>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):  # noqa: ANN002
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(tmp_path / "leaf.pem", tmp_path / "leaf.key")
    server.socket = ctx.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield {"url": f"https://localhost:{server.server_address[1]}/", "bundle": bundle, "ca": ca_cert, "leaf": cert}
    server.shutdown()


async def _open(home: Path, url: str) -> str:
    """Title of the page a fresh Chromium with this HOME opens, or the network error."""
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        try:
            browser = await p.chromium.launch(env={"HOME": str(home)}, args=["--no-proxy-server"])
        except Exception as exc:  # noqa: BLE001
            pytest.skip(f"chromium not available: {exc}")
        try:
            page = await browser.new_page()
            try:
                await page.goto(url, timeout=15000)
            except Exception as exc:  # noqa: BLE001
                return str(exc).splitlines()[0]
            return await page.title()
        finally:
            await browser.close()


async def test_the_browser_trusts_the_proxy_ca_only_after_it_is_added(proxy_site, tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    before = await _open(home, proxy_site["url"])
    assert "ERR_CERT_AUTHORITY_INVALID" in before  # the failure seen behind a TLS-inspecting proxy

    assert trust.trust_in_browser(home, [proxy_site["bundle"]]) == 1
    assert await _open(home, proxy_site["url"]) == "Behind the proxy"
    assert trust.trust_in_browser(home, [proxy_site["bundle"]]) == 0  # idempotent at every start


async def test_verification_stays_on_for_certificates_no_trusted_ca_signed(proxy_site, tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    _, other_ca = _ca("Some other CA")
    other = tmp_path / "other.pem"
    other.write_text(_pem(other_ca) + _pem(proxy_site["leaf"]))  # an unrelated CA, and the site's own leaf
    assert len(trust.bundle_cas([other])) == 1  # the leaf is not a CA: never trusted to sign
    trust.trust_in_browser(home, [other])
    assert "ERR_CERT_AUTHORITY_INVALID" in await _open(home, proxy_site["url"])


def test_each_ca_of_the_bundles_is_added_once(proxy_site, tmp_path: Path) -> None:
    _, root = _ca("A public root")
    a, b = tmp_path / "a.pem", tmp_path / "b.pem"
    a.write_text(_pem(root) + "\n" + _pem(proxy_site["ca"]))
    b.write_text(_pem(proxy_site["ca"]) + _pem(proxy_site["leaf"]))
    assert trust.bundle_cas([a, b]) == [_pem(root).strip(), _pem(proxy_site["ca"]).strip()]


def test_the_bundle_comes_from_the_environment(tmp_path: Path) -> None:
    a, b = tmp_path / "a.pem", tmp_path / "b.pem"
    a.write_text("")
    b.write_text("")
    env = {"SSL_CERT_FILE": str(b), "NIGHTSKILL_CA_BUNDLE": str(a), "REQUESTS_CA_BUNDLE": str(tmp_path / "missing.pem")}
    assert trust.env_bundles(env) == [a, b]


async def test_live_the_browser_driver_opens_a_site_behind_this_environments_proxy(tmp_path: Path, monkeypatch) -> None:
    """Behind a real TLS-inspecting proxy (its CAs in SSL_CERT_FILE and the like), the driver opens a site that
    failed before with ERR_CERT_AUTHORITY_INVALID. Skipped where no such proxy is configured."""
    if not trust.env_bundles():
        pytest.skip("no CA bundle configured in this environment")
    import httpx

    try:  # the rest of the environment reaches the site: the browser must too
        httpx.get("https://pypi.org/", timeout=10, verify=str(trust.env_bundles()[0])).raise_for_status()
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"pypi.org not reachable here: {exc}")
    from playwright.async_api._generated import BrowserType

    from nightskill.drivers import browser as B

    real_launch = BrowserType.launch

    async def headless(self, **kwargs):  # noqa: ANN001, ANN003
        kwargs["headless"] = True
        return await real_launch(self, **kwargs)

    monkeypatch.setattr(BrowserType, "launch", headless)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(B, "_CA_TRUSTED", False)
    d = B.BrowserDriver()
    try:
        await d.launch({"name": "pypi", "url": "https://pypi.org/"})
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"chromium not available: {exc}")
    try:
        snap = await d.snapshot()
        assert not snap.error, snap.error
        assert "PyPI" in snap.window_title
    finally:
        await d.close()
