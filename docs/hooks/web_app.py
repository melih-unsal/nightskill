"""Fits the docs next to the web app, at https://nightskill.web.app/docs/.

That place allows no script inside a page, and it has a limit of traffic for each month. So the scripts of the theme become files,
and with NIGHTSKILL_MEDIA set, videos and pictures are loaded from that address, where the old docs site keeps serving them.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
from pathlib import Path
from typing import Any

MEDIA = os.environ.get("NIGHTSKILL_MEDIA", "")
APP = os.environ.get("NIGHTSKILL_APP", "")  # the newest app that people can get, e.g. 1.0.1
FILES = os.environ.get("NIGHTSKILL_APP_FILES", "").split()  # and what there is of it
KINDS = r"\.(?:mp4|gif|png|jpe?g|webm|webp)"
LINK = re.compile(r"((?:src|href|poster|content)=\"|\"image\": \")([^\"#?]+" + KINDS + r")(?=[\"#?])")
SCRIPT = re.compile(r"<script>(.*?)</script>", re.S)
MERMAID = "https://unpkg.com/mermaid@11/dist/mermaid.min.js"
scripts: dict[str, str] = {}


def media(html: str, url: str, site: str) -> str:
    """The same page with each video and picture at MEDIA."""
    def there(m: re.Match[str]) -> str:
        link = m[2]
        if link.startswith(site):
            link = link[len(site):]
        elif re.match(r"[a-z]+:|//", link):
            return m[0]
        elif not link.startswith("/"):
            parts = [p for p in url.split("/")[:-1] if p]
            for step in link.split("/"):
                if step == "..":
                    parts = parts[:-1]
                elif step != ".":
                    parts.append(step)
            link = "/".join(parts)
        return m[1] + MEDIA + link.removeprefix("/docs/")
    return LINK.sub(there, html)


def outside(html: str, base: str) -> str:
    """The same page with each script of its own in a file."""
    def named(m: re.Match[str]) -> str:
        name = hashlib.sha256(m[1].encode()).hexdigest()[:12] + ".js"
        scripts[name] = m[1]
        return f'<script src="{base}/assets/own/{name}"></script>'
    return SCRIPT.sub(named, html)


def on_page_markdown(markdown: str, **_: Any) -> str:
    if not APP:
        return markdown
    markdown = re.sub(r"(/app-v|/nightskill-)\d+\.\d+\.\d+", rf"\g<1>{APP}", markdown)
    # A kind of package that comes with the next app has no file yet, so its link leads to the page with all files.
    return re.sub(r"/releases/download/(app-v[\d.]+)/([^)\s]+)",
                  lambda m: m[0] if m[2] in FILES else f"/releases/tag/{m[1]}", markdown)


def on_post_page(output: str, page: Any, config: Any) -> str:
    output = outside(output, "/".join([".."] * page.url.count("/")) or ".")
    return media(output, page.url, config["site_url"]) if MEDIA else output


def on_post_template(output: str, template_name: str, config: Any) -> str:
    return outside(output, config["site_url"].rstrip("/")) if template_name.endswith(".html") else output


def on_post_build(config: Any) -> None:
    site = Path(config["site_dir"])
    (site / "assets" / "own").mkdir(parents=True, exist_ok=True)
    for name, text in scripts.items():
        (site / "assets" / "own" / name).write_text(text)
    if not MEDIA:
        return
    for f in site.rglob("*"):
        if f.is_file() and re.search(KINDS + "$", f.name):
            f.unlink()
    shutil.rmtree(site / "files", ignore_errors=True)
    # The two pages with a diagram get the drawing code from here and not from another site.
    for f in (site / "assets" / "javascripts").glob("bundle.*.js"):
        f.write_text(f.read_text().replace(MERMAID, "/docs/assets/mermaid.min.js"))
