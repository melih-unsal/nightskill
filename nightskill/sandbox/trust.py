"""Trust the certificate authorities of a TLS-inspecting proxy in the sandbox browser.

Behind a corporate or sandbox proxy that inspects TLS, every HTTPS site is signed by the proxy's own CA.
Python, curl and git read that CA from a bundle (SSL_CERT_FILE and friends), but Chromium on Linux trusts
only its own root store plus the NSS database in $HOME/.pki/nssdb. Pages then fail with
ERR_CERT_AUTHORITY_INVALID, often only for some sites (one proxy re-signs a host with another CA).

This module copies the CAs of the environment's bundle (NIGHTSKILL_CA_BUNDLE, SSL_CERT_FILE, ...) into that NSS
database, so the browser verifies certificates exactly as the rest of the environment does. Without such a
bundle nothing changes: the browser keeps its own root store.
Verification is never turned off: a certificate signed by no trusted CA still fails.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
from pathlib import Path

try:
    from nightskill.log import get_logger
except ImportError:  # the sandbox image has the drivers and the sandbox, not the rest of nightskill
    import logging

    class _Log:
        def __init__(self, base: logging.Logger) -> None:
            self.base = base

        def __getattr__(self, level: str):  # structlog style: log.info("event", key=value)
            return lambda event, **kw: getattr(self.base, level)("%s %s", event, kw)

    def get_logger(name: str) -> _Log:  # type: ignore[misc]
        return _Log(logging.getLogger(name))

log = get_logger(__name__)

# Where the environment says its trusted CAs are, most specific first.
BUNDLE_VARS = ("NIGHTSKILL_CA_BUNDLE", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE", "NODE_EXTRA_CA_CERTS")
PEM = re.compile(r"-----BEGIN CERTIFICATE-----\s.+?-----END CERTIFICATE-----", re.S)
NICK_PREFIX = "nightskill-ca-"


def env_bundles(environ: dict[str, str] | None = None) -> list[Path]:
    env = os.environ if environ is None else environ
    out: list[Path] = []
    for var in BUNDLE_VARS:
        p = Path(env.get(var, "")) if env.get(var) else None
        if p and p.is_file() and p not in out:
            out.append(p)
    return out


def _load(pem: str):  # noqa: ANN202
    import warnings

    from cryptography import x509

    with warnings.catch_warnings():  # some old public roots have a negative serial number: still valid CAs
        warnings.simplefilter("ignore")
        try:
            return x509.load_pem_x509_certificate(pem.encode())
        except ValueError:
            return None


def _der(pem: str) -> bytes | None:
    from cryptography.hazmat.primitives.serialization import Encoding

    cert = _load(pem)
    return cert.public_bytes(Encoding.DER) if cert is not None else None


def is_ca(pem: str) -> bool:
    """Only a certificate authority may sign sites: a leaf certificate in a bundle is not trusted to."""
    from cryptography import x509

    cert = _load(pem)
    try:
        return cert is not None and bool(cert.extensions.get_extension_for_class(x509.BasicConstraints).value.ca)
    except x509.ExtensionNotFound:
        return False


def certificates(text: str) -> list[str]:
    return PEM.findall(text)


def bundle_cas(bundles: list[Path]) -> list[str]:
    """The certificate authorities of the bundles, each once. Leaf certificates are left out."""
    out, seen = [], set()
    for p in bundles:
        for pem in certificates(p.read_text(errors="ignore")):
            der = _der(pem)
            if der and der not in seen and is_ca(pem):
                seen.add(der)
                out.append(pem)
    return out


def nickname(pem: str) -> str:
    return NICK_PREFIX + hashlib.sha256(_der(pem) or pem.encode()).hexdigest()[:16]


def nss_dirs(home: Path) -> list[Path]:
    """The NSS databases Chromium may read. Chromium used $HOME/.pki/nssdb; newer builds (Chrome for Testing,
    which Playwright runs) use $XDG_DATA_HOME/pki/nssdb (~/.local/share/pki/nssdb) and keep the old one
    only when it already exists. A CA only in the old place is never seen by a fresh browser profile (the
    certificate error on pypi.org behind a TLS-inspecting proxy), so both are kept in step."""
    xdg = os.environ.get("XDG_DATA_HOME")
    return [home / ".pki" / "nssdb", (Path(xdg) if xdg else home / ".local" / "share") / "pki" / "nssdb"]


def nss_dir(home: Path) -> Path:
    return nss_dirs(home)[0]


def trusted_nicknames(home: Path, db: Path | None = None) -> set[str]:
    db = db or nss_dir(home)
    if not (db / "cert9.db").exists():
        return set()
    out = subprocess.run(["certutil", "-L", "-d", f"sql:{db}"], capture_output=True, text=True, check=False).stdout
    return {line.rsplit(None, 1)[0].strip() for line in out.splitlines() if line.startswith(NICK_PREFIX)}


def trust_in_browser(home: Path | None = None, bundles: list[Path] | None = None) -> int:
    """Adds the CAs of the environment's bundle to the browser's NSS database. Returns how many were added.

    Safe to call at every start: CAs already there are skipped."""
    return trust_pems(bundle_cas(env_bundles() if bundles is None else bundles), home)


def trust_pems(cas: list[str], home: Path | None = None) -> int:
    """Adds these CA certificates (PEM) to the browser's NSS database. Returns how many were new."""
    home = Path(home or os.environ.get("HOME") or Path.home())
    cas = [pem for pem in cas if is_ca(pem)]
    if not cas:
        return 0
    if shutil.which("certutil") is None:
        log.warning("ca_trust_skipped", reason="certutil not installed (package libnss3-tools)", cas=len(cas))
        return 0
    added = 0
    for db in nss_dirs(home):
        if not (db / "cert9.db").exists():
            db.mkdir(parents=True, exist_ok=True)
            subprocess.run(["certutil", "-N", "-d", f"sql:{db}", "--empty-password"], check=True, capture_output=True)
        have = trusted_nicknames(home, db)
        new = 0
        for pem in cas:
            nick = nickname(pem)
            if nick in have:
                continue
            # "C,," trusts the CA to sign server certificates, and nothing else (no e-mail, no code signing).
            subprocess.run(["certutil", "-A", "-d", f"sql:{db}", "-n", nick, "-t", "C,,"], input=pem.encode(),
                           check=True, capture_output=True)
            new += 1
        added = max(added, new)
    if added:
        log.info("ca_trusted_in_browser", added=added, nssdb=", ".join(str(d) for d in nss_dirs(home)))
    return added
