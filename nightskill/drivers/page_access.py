"""Page access: what keeps a web app from showing, read without a model.

A web app can be on the screen and still not be the app: a certificate error page, a bot check
("Just a moment..."), a cookie wall, a "429 Too Many Requests" page, a proxy error. The explorer would
then learn that page instead of the app. This module runs next to the browser (in the slot daemon) and
gives the access agent (agents/access.py) what it needs:

* `classify(status)`: a cheap, rule based first guess of the kind of block, from the page's title,
  text, HTTP status, load error and frames. No model call.
* `tls_diagnose(host)`: why a certificate is refused. The site is checked with the trust of the
  operating system and the environment's CA bundle (what Python, curl and git trust). When those accept
  it, the CA that signed it is missing only from the browser's own store, and `trust_issuer` adds exactly
  that CA (a TLS-inspecting proxy's CA, as for pypi.org behind a corporate proxy).
  Verification is never turned off: a certificate nobody trusts stays refused.
* `OVERLAY_JS`: finds a consent banner or a modal on top of the page and its dismiss buttons.

An "I am human" box or a CAPTCHA is not treated as a block here: the page goes on to the explorer, whose
vision model sees it like any other page.
"""

from __future__ import annotations

import os
import re
import socket
import ssl
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from urllib.request import getproxies, proxy_bypass

KINDS = ("ok", "cert_error", "network_error", "auto_check", "human_check", "rate_limited", "overlay", "blocked",
         "app_error", "unknown")

CERT_ERRORS = re.compile(r"ERR_CERT_|ERR_SSL_|SSL_ERROR|NET::ERR_CERT|certificate", re.I)
NET_ERRORS = re.compile(r"ERR_(NAME_NOT_RESOLVED|CONNECTION_\w+|TUNNEL_CONNECTION_FAILED|PROXY_\w+|TIMED_OUT|"
                        r"INTERNET_DISCONNECTED|ADDRESS_UNREACHABLE|EMPTY_RESPONSE|NETWORK_CHANGED|ABORTED)")
# Load errors that waiting does not fix: the host does not resolve, nothing listens there, the address is wrong.
# A run stops on one of these before planning (agents/orchestrator.check_reachable); a timeout, a reset
# connection or a proxy hiccup is retried by the access agent instead.
PERMANENT_NET_ERRORS = re.compile(r"ERR_(NAME_NOT_RESOLVED|NAME_RESOLUTION_FAILED|CONNECTION_REFUSED|ADDRESS_UNREACHABLE|"
                                  r"ADDRESS_INVALID|INVALID_URL|UNKNOWN_URL_SCHEME|DISALLOWED_URL_SCHEME)")
PERMANENT_WHY = {"NAME_NOT_RESOLVED": "its host name does not resolve", "NAME_RESOLUTION_FAILED": "its host name does not resolve",
                 "CONNECTION_REFUSED": "nothing accepts connections at that address",
                 "ADDRESS_UNREACHABLE": "that address cannot be reached from here"}
# Bot checks that finish on their own when the browser waits (a JavaScript check).
AUTO_CHECK_TITLES = re.compile(r"^(just a moment|one moment|please wait|checking your browser|attention required|"
                               r"ddos-guard|security check)\b", re.I)
AUTO_CHECK_TEXT = re.compile(r"(checking (if the site connection is secure|your browser)|performing security verification|"
                             r"verifying you are human|enable javascript and cookies to continue|"
                             r"this process is automatic|ddos protection by)", re.I)
# The app itself failed to start and says so, often on a card with a Reload button: WhatsApp Web's "An unexpected
# error occurred" ("Beklenmeyen bir hata olustu" in Turkish). A reload may fix it; exploring it never does.
APP_ERROR_TEXT = re.compile(
    r"(an unexpected error|unexpected error (has )?occurred|something went wrong|an error (has )?occurred|"
    r"beklenmeyen bir hata|bir hata olu[s\u015f]tu|bir [s\u015f]eyler ters gitti|"
    r"ein (unerwarteter )?fehler ist aufgetreten|une erreur (inattendue )?(s'est produite|est survenue)|"
    r"(se produjo|ha ocurrido) un error|si [e\u00e8] verificato un errore|ocorreu um erro)", re.I)
APP_ERROR_MAX_TEXT = 600  # a whole page that is mostly that message, not an article that mentions an error

# Frames of a check widget: a bot check page that holds one is told apart from a plain one.
HUMAN_FRAMES = re.compile(r"challenges\.cloudflare\.com/.+turnstile|/cdn-cgi/challenge-platform/.+/(turnstile|managed)|"
                          r"hcaptcha\.com|recaptcha/(api2|enterprise)/(anchor|bframe)|captcha-delivery\.com|"
                          r"arkoselabs\.com|funcaptcha", re.I)
RATE_TEXT = re.compile(r"(too many requests|rate limit(ed)?|slow down|try again (later|in \d+))", re.I)
BLOCK_TEXT = re.compile(r"(access denied|you have been blocked|request blocked|forbidden|error 1020|not authorized to "
                        r"access|host not in allowlist)", re.I)


def permanent_network_error(status: dict[str, Any]) -> str | None:
    """Why the page cannot load for good ("its host name does not resolve (net::ERR_NAME_NOT_RESOLVED)"), or None
    for a page that loaded, or failed in a way that a wait may fix."""
    m = PERMANENT_NET_ERRORS.search(status.get("load_error") or "")
    if not m:
        return None
    why = PERMANENT_WHY.get(m.group(1), "the address is not valid")
    return f"{why} (net::{m.group(0)})"


def classify(status: dict[str, Any]) -> tuple[str, str]:
    """(kind, why) from a page status (see BrowserDriver.page_status). Rules only, no model.

    "unknown" means the rules cannot tell: a model looks at the screenshot then."""
    title = (status.get("title") or "").strip()
    text = status.get("text") or ""
    err = status.get("load_error") or ""
    url = status.get("url") or ""
    code = status.get("http_status")
    frames = " ".join(status.get("frames") or [])
    if err and CERT_ERRORS.search(err):
        return "cert_error", err[:160]
    if url.startswith("chrome-error://") and CERT_ERRORS.search(text + title):
        return "cert_error", "the browser shows a certificate error page"
    if err and NET_ERRORS.search(err):
        return "network_error", err[:160]
    if url.startswith("chrome-error://"):
        return "network_error", (err or "the browser shows its error page")[:160]
    widget = bool(HUMAN_FRAMES.search(frames))
    if AUTO_CHECK_TITLES.search(title) or (AUTO_CHECK_TEXT.search(text) and len(text) < 3000):
        # A bot check page often passes by itself after a few seconds, even when it holds a check widget:
        # the agent waits first (see agents/access.py).
        return "auto_check", f"a bot check page ({title or 'no title'})" + (" with a human check widget" if widget else "")
    if code == 429 or (RATE_TEXT.search(title) or (RATE_TEXT.search(text) and len(text) < 1500)):
        return "rate_limited", f"HTTP {code}" if code == 429 else "the page says to slow down"
    if code in (401, 403, 451) or (BLOCK_TEXT.search(title) or (BLOCK_TEXT.search(text) and len(text) < 1500)):
        return "blocked", f"HTTP {code}: {title or text[:80]}"
    overlay_text = ((status.get("overlay") or {}).get("text") or "").strip()
    if APP_ERROR_TEXT.search(overlay_text) or (len(text.strip()) < APP_ERROR_MAX_TEXT and APP_ERROR_TEXT.search(text)):
        return "app_error", f"the app shows an error: {(overlay_text or text.strip())[:100]!r}"
    if status.get("overlay"):
        return "overlay", f"something covers the page: {status['overlay'].get('text', '')[:80]!r}"
    if code and code >= 500:
        return "network_error", f"HTTP {code} from the server"
    if len(text.strip()) < 40 and not status.get("controls"):
        return "unknown", "the page shows almost nothing"
    return "ok", ""


# TLS ---------------------------------------------------------------------------------------------

SYSTEM_BUNDLES = ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt", "/etc/ssl/cert.pem")


def trust_bundles() -> list[Path]:
    """What the rest of the environment trusts: the CA bundle variables, then the system store."""
    from nightskill.sandbox.trust import env_bundles

    out = env_bundles()
    for p in SYSTEM_BUNDLES:
        path = Path(p)
        if path.is_file() and path not in out:
            out.append(path)
    return out


def _proxy_for(host: str) -> tuple[str, int] | None:
    if proxy_bypass(host):
        return None
    proxy = getproxies().get("https")
    if not proxy:
        return None
    u = urlparse(proxy if "://" in proxy else f"http://{proxy}")
    return (u.hostname or "", u.port or 80) if u.hostname else None


def _connect(host: str, port: int, timeout: float) -> socket.socket:
    """A TCP connection to host:port, through the HTTPS proxy of the environment when there is one."""
    proxy = _proxy_for(host)
    if proxy is None:
        return socket.create_connection((host, port), timeout=timeout)
    sock = socket.create_connection(proxy, timeout=timeout)
    sock.sendall(f"CONNECT {host}:{port} HTTP/1.1\r\nHost: {host}:{port}\r\n\r\n".encode())
    reply = b""
    while b"\r\n\r\n" not in reply and len(reply) < 8192:
        chunk = sock.recv(1024)
        if not chunk:
            break
        reply += chunk
    first = reply.split(b"\r\n", 1)[0].decode(errors="replace")
    if " 200" not in first:
        sock.close()
        raise ConnectionError(f"the proxy refused the tunnel to {host}: {first or 'no answer'}")
    return sock


def _context(bundles: list[Path] | None) -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    for b in bundles or []:
        try:
            ctx.load_verify_locations(cafile=str(b))
        except (OSError, ssl.SSLError):
            continue
    return ctx


def _chain(host: str, port: int, timeout: float) -> list[bytes]:
    """The certificates the server sends, leaf first (DER, unverified: only to read who signed them)."""
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    with _connect(host, port, timeout) as raw, ctx.wrap_socket(raw, server_hostname=host) as tls:
        if hasattr(tls, "get_unverified_chain"):  # Python 3.13+
            chain = [c if isinstance(c, bytes) else c.public_bytes(ssl.Encoding.DER) if hasattr(c, "public_bytes")
                     else ssl.PEM_cert_to_DER_cert(str(c)) for c in tls.get_unverified_chain() or []]
            if chain:
                return chain
        leaf = tls.getpeercert(binary_form=True) or b""
    return _chain_openssl(host, port, timeout) or [leaf]


def _chain_openssl(host: str, port: int, timeout: float) -> list[bytes]:
    """Python before 3.13 gives only the leaf: ask openssl for the whole chain the server sends."""
    import shutil
    import subprocess

    if shutil.which("openssl") is None:
        return []
    cmd = ["openssl", "s_client", "-showcerts", "-servername", host, "-connect", f"{host}:{port}"]
    proxy = _proxy_for(host)
    if proxy is not None:
        cmd += ["-proxy", f"{proxy[0]}:{proxy[1]}"]
    try:
        out = subprocess.run(cmd, input=b"", capture_output=True, timeout=timeout).stdout.decode(errors="replace")
    except (OSError, subprocess.TimeoutExpired):
        return []
    from nightskill.sandbox.trust import certificates

    return [ssl.PEM_cert_to_DER_cert(pem) for pem in certificates(out)]


def issuer_in(chain_der: list[bytes] | bytes, bundles: list[Path]) -> str | None:
    """The CA certificate (PEM) of these bundles that anchors the chain the server sent, or None.

    The leaf is often signed by an intermediate the server sends along ("... Issuing CA"), and only the
    root above it is in a bundle: the chain is followed up to the first certificate a bundle CA signed."""
    from cryptography import x509

    from nightskill.sandbox.trust import _load, bundle_cas

    chain = [chain_der] if isinstance(chain_der, bytes) else list(chain_der)
    certs = [x509.load_der_x509_certificate(d) for d in chain if d]
    cas = [(pem, _load(pem)) for pem in bundle_cas(bundles)]
    for cert in certs:
        for pem, ca in cas:
            if ca is None:
                continue
            if ca == cert:
                return pem
            if ca.subject != cert.issuer:
                continue
            try:
                cert.verify_directly_issued_by(ca)
            except Exception:  # noqa: BLE001 - same name, other key: not this CA
                continue
            return pem
    return None


def verify_chain(chain_der: list[bytes], anchor_pem: str, host: str) -> str:
    """'' when anchor_pem vouches for this chain and host (signatures, dates, name), else why not."""
    from cryptography import x509

    from nightskill.sandbox.trust import _load

    certs = [x509.load_der_x509_certificate(d) for d in chain_der if d]
    if not certs:
        return "no certificate"
    anchor = _load(anchor_pem)
    try:
        from cryptography.x509.verification import PolicyBuilder, Store
    except ImportError:  # cryptography < 42: signatures along the chain and the dates only
        import datetime as dt

        now = dt.datetime.now(dt.timezone.utc)
        for c in certs:
            if not (c.not_valid_before_utc <= now <= c.not_valid_after_utc):
                return f"{c.subject.rfc4514_string()} is not valid now"
        return ""
    import ipaddress

    try:
        name = x509.IPAddress(ipaddress.ip_address(host))
    except ValueError:
        name = x509.DNSName(host)
    try:
        verifier = PolicyBuilder().store(Store([anchor])).build_server_verifier(name)
        verifier.verify(certs[0], [c for c in certs[1:] if c != anchor])
    except Exception as exc:  # noqa: BLE001
        return f"the chain does not verify: {exc}"[:200]
    return ""


def tls_diagnose(host: str, port: int = 443, timeout: float = 10.0, chain: list[bytes] | None = None) -> dict[str, Any]:
    """Does the environment (OS store + CA bundle) trust this site, and which CA anchors it?

    `chain` is what the browser received (the driver reads it from Chromium): behind a local TLS-inspecting
    proxy the browser and this process may be answered by different signers, and only the browser's chain
    matters. Without it the site is checked over a connection of this process.

    {"host", "env_trusts": bool, "issuer": str, "anchor": str, "issuer_pem": PEM or None, "error": str}"""
    from cryptography import x509

    bundles = trust_bundles()
    out: dict[str, Any] = {"host": host, "env_trusts": False, "issuer": "", "anchor": "", "issuer_pem": None, "error": "",
                           "source": "browser" if chain else "connection"}
    if chain:
        out["issuer"] = x509.load_der_x509_certificate(chain[0]).issuer.rfc4514_string()[:200]
        out["issuer_pem"] = issuer_in(chain, bundles)
        if out["issuer_pem"] is None:
            out["error"] = "no CA this environment trusts signed the certificate the browser got"
            return out
        why = verify_chain(chain, out["issuer_pem"], host)
        if why:
            out["issuer_pem"], out["error"] = None, why
            return out
        out["env_trusts"] = True
    else:
        try:
            chain = _chain(host, port, timeout)
            out["issuer"] = x509.load_der_x509_certificate(chain[0]).issuer.rfc4514_string()[:200]
        except Exception as exc:  # noqa: BLE001
            out["error"] = f"could not reach {host}:{port}: {exc}"[:300]
            return out
        try:
            with _connect(host, port, timeout) as raw, _context(bundles).wrap_socket(raw, server_hostname=host):
                out["env_trusts"] = True
        except ssl.SSLCertVerificationError as exc:
            out["error"] = f"no trusted CA signed this certificate: {exc.verify_message}"
            return out
        except Exception as exc:  # noqa: BLE001
            out["error"] = f"TLS check failed: {exc}"[:300]
            return out
        out["issuer_pem"] = issuer_in(chain, bundles)
        if out["issuer_pem"] is None:
            out["error"] = "the environment trusts the site, but the CA that anchors it is not in a bundle file"
            return out
    from nightskill.sandbox.trust import _load

    out["anchor"] = _load(out["issuer_pem"]).subject.rfc4514_string()[:200]
    return out


def trust_issuer(host: str, home: Path | None = None, port: int = 443, chain: list[bytes] | None = None) -> dict[str, Any]:
    """Trust, in the browser, the CA the environment already trusts for host. Nothing else."""
    from nightskill.sandbox.trust import trust_pems

    diag = tls_diagnose(host, port, chain=chain)
    diag["added"] = 0
    if diag["env_trusts"] and diag["issuer_pem"]:
        diag["added"] = trust_pems([diag["issuer_pem"]], Path(home or os.environ.get("HOME") or Path.home()))
        diag["trusted"] = True
    else:
        diag["trusted"] = False
    diag.pop("issuer_pem", None)
    return diag


# Overlays ----------------------------------------------------------------------------------------

# A consent banner or a modal: a fixed or sticky element (or a dialog) over a large part of the page, or
# a cookie banner of any size. Returns its text and the buttons that close it, best first.
OVERLAY_JS = r"""
() => {
  const vis = (el) => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
    return r.width > 2 && r.height > 2 && s.visibility !== 'hidden' && s.display !== 'none' && parseFloat(s.opacity) > 0.05; };
  const text = (el) => (el.innerText || '').replace(/\s+/g, ' ').trim();
  const area = innerWidth * innerHeight;
  const COOKIE = /cookie|consent|gdpr|privacy (choices|preferences)|çerez|we value your privacy|tracking technologies/i;
  const cands = [];
  for (const el of document.querySelectorAll('body *')) {
    const s = getComputedStyle(el);
    const fixed = s.position === 'fixed' || s.position === 'sticky';
    const dialog = el.matches('dialog[open], [role=dialog], [role=alertdialog], [aria-modal=true]');
    if (!(fixed || dialog) || !vis(el)) continue;
    const r = el.getBoundingClientRect();
    const share = (Math.min(r.right, innerWidth) - Math.max(r.left, 0)) * (Math.min(r.bottom, innerHeight) - Math.max(r.top, 0)) / area;
    const t = text(el);
    const cookie = COOKIE.test(t.slice(0, 600));
    if (!(cookie || (share > 0.3 && t.length > 0) || (dialog && share > 0.08))) continue;
    if (r.top < 2 && r.height < 120 && !cookie) continue;  // a site header, not an overlay
    cands.push({el, share, cookie, t});
  }
  if (!cands.length) return null;
  cands.sort((a, b) => (b.cookie - a.cookie) || (b.share - a.share));
  const top = cands[0];
  const ACCEPT = /^(accept( all)?( cookies)?|allow( all)?( cookies)?|agree|i agree|ok(ay)?|got it|i understand|tümünü kabul et|kabul et|continue)$/i;
  const REJECT = /^(reject( all)?|decline|deny|necessary only|only (necessary|essential)( cookies)?|reddet)$/i;
  const CLOSE = /^(close|dismiss|no,? thanks|not now|maybe later|skip|×|✕|x|kapat)$/i;
  const buttons = [];
  for (const b of top.el.querySelectorAll('button, [role=button], a, input[type=button], input[type=submit]')) {
    if (!vis(b)) continue;
    const name = (b.getAttribute('aria-label') || text(b) || b.value || '').trim().slice(0, 60);
    const rank = REJECT.test(name) ? 0 : ACCEPT.test(name) ? 1 : CLOSE.test(name) ? 2 : 9;
    if (rank === 9) continue;
    const r = b.getBoundingClientRect();
    buttons.push({name, rank, x: Math.round(r.left + r.width / 2), y: Math.round(r.top + r.height / 2)});
  }
  buttons.sort((a, b) => a.rank - b.rank);
  return {text: top.t.slice(0, 300), cookie: top.cookie, share: Math.round(top.share * 100) / 100, buttons: buttons.slice(0, 5)};
}
"""
