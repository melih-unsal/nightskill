"""The "learned by nightskill" badge: show in a README that AI agents can use an app, and how many tools they get.

Every learned app gets two files next to its report:

    badge.svg    the badge itself, for a README in the same repository or a docs page
    badge.json   a shields.io endpoint, so a badge on img.shields.io updates when the tools change

`nightskill badge APP` writes both and prints the snippet to paste, in Markdown, HTML or reStructuredText.
An app in the hub links to its page there; any other app gets a static shields.io badge that needs no hosting.
"""

from __future__ import annotations

import json
from html import escape
from pathlib import Path
from typing import Any
from urllib.parse import quote

from nightskill.hub import RAW, UPSTREAM

LABEL = "learned by nightskill"
COLOR = "6f42c1"
LABEL_COLOR = "555"
FORMATS = ("markdown", "html", "rst")
REPO_URL = f"https://github.com/{UPSTREAM}"

# Widths of Verdana 11px (what shields.io uses), close enough for the text to sit in the middle of its box.
_NARROW = set("fijlrtI.,:;!|' ()[]1")
_WIDE = set("mwMW@%")


def _text_width(text: str) -> int:
    width = 0.0
    for ch in text:
        if ch in _NARROW:
            width += 4.0
        elif ch in _WIDE:
            width += 10.0
        elif ch.isupper() or ch.isdigit():
            width += 7.5
        else:
            width += 6.6
    return int(round(width))


def tool_count(app_dir: Path) -> int:
    specs = app_dir / "mcp_server" / "tool_specs.json"
    return len(json.loads(specs.read_text())) if specs.exists() else 0


def message(app_dir: Path) -> str:
    n = tool_count(app_dir)
    return f"{n} tool" if n == 1 else f"{n} tools"


def endpoint(app_dir: Path) -> dict[str, Any]:
    """The shields.io endpoint JSON: https://shields.io/badges/endpoint-badge"""
    return {"schemaVersion": 1, "label": LABEL, "message": message(app_dir), "color": COLOR,
            "labelColor": LABEL_COLOR}


def svg(label: str, msg: str, color: str = COLOR, label_color: str = LABEL_COLOR) -> str:
    """A flat badge, the same shape as the shields.io one."""
    lw, mw = _text_width(label) + 10, _text_width(msg) + 10
    w = lw + mw
    lab, mes = escape(label), escape(msg)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="20" role="img" aria-label="{lab}: {mes}">'
        f"<title>{lab}: {mes}</title>"
        '<linearGradient id="s" x2="0" y2="100%"><stop offset="0" stop-color="#bbb" stop-opacity=".1"/>'
        '<stop offset="1" stop-opacity=".1"/></linearGradient>'
        f'<clipPath id="r"><rect width="{w}" height="20" rx="3" fill="#fff"/></clipPath>'
        f'<g clip-path="url(#r)"><rect width="{lw}" height="20" fill="#{label_color}"/>'
        f'<rect x="{lw}" width="{mw}" height="20" fill="#{color}"/><rect width="{w}" height="20" fill="url(#s)"/></g>'
        '<g fill="#fff" text-anchor="middle" font-family="Verdana,Geneva,DejaVu Sans,sans-serif" font-size="11">'
        f'<text x="{lw / 2:g}" y="15" fill="#010101" fill-opacity=".3">{lab}</text>'
        f'<text x="{lw / 2:g}" y="14">{lab}</text>'
        f'<text x="{lw + mw / 2:g}" y="15" fill="#010101" fill-opacity=".3">{mes}</text>'
        f'<text x="{lw + mw / 2:g}" y="14">{mes}</text></g></svg>\n'
    )


def write(app_dir: Path) -> tuple[Path, Path]:
    """Write badge.svg and badge.json of the app in `app_dir`; called whenever its tools are written."""
    data = endpoint(app_dir)
    svg_path, json_path = app_dir / "badge.svg", app_dir / "badge.json"
    svg_path.write_text(svg(data["label"], data["message"]))
    json_path.write_text(json.dumps(data, indent=2) + "\n")
    return svg_path, json_path


def _static_part(text: str) -> str:
    return quote(text.replace("-", "--").replace("_", "__"), safe="")


def urls(app: str, app_dir: Path, in_hub: bool) -> tuple[str, str]:
    """(image, link). In the hub: a live endpoint badge and the app's page. Elsewhere: a static badge and the project."""
    if in_hub:
        image = "https://img.shields.io/endpoint?url=" + quote(f"{RAW}/{app}/badge.json", safe="")
        return image, f"{REPO_URL}/tree/main/outputs/{app}"
    image = f"https://img.shields.io/badge/{_static_part(LABEL)}-{_static_part(message(app_dir))}-{COLOR}"
    return image, REPO_URL


def snippet(app: str, app_dir: Path, in_hub: bool, fmt: str = "markdown") -> str:
    image, link = urls(app, app_dir, in_hub)
    alt = f"{LABEL}: {message(app_dir)}"
    if fmt == "markdown":
        return f"[![{alt}]({image})]({link})"
    if fmt == "html":
        return f'<a href="{link}"><img src="{image}" alt="{escape(alt)}"></a>'
    if fmt == "rst":
        return f".. image:: {image}\n   :target: {link}\n   :alt: {alt}"
    raise ValueError(f"unknown format {fmt!r}: use one of {', '.join(FORMATS)}")
