"""How a value is found on a page again, worked out from the page itself: no model.

The page is its text as web_job.plain gives it, a line for each control or text. A value is found by the words before it in its own
line, or by the nearest line above that is a label."""

from __future__ import annotations

import re
from collections.abc import Iterator

SAYS_DONE = re.compile(
    r"\b(success\w*|(?:has|have|was|were|been|is|are) (?:\w+ )?(?:added|saved|created|sent|updated|submitted|received|placed|booked|deleted|removed|registered|published)|"
    r"(?:added|saved|created|sent|updated|submitted|placed|booked|deleted|published)(?: to [\w ]+)?[.!]|thank you|thanks for|confirmed|complete(?:d)?[.!]|"
    r"ba\u015far\u0131\w*|eklendi|kaydedildi|olu\u015fturuldu|g\u00f6nderildi|g\u00fcncellendi|al\u0131nd\u0131|tamamland\u0131|silindi|te\u015fekk\u00fcr\w*|"
    r"erfolgreich|gespeichert|hinzugef\u00fcgt|gesendet|enregistr\u00e9\w*|envoy\u00e9\w*|merci|guardado|enviado|gracias|salvato|inviato|grazie)", re.I)
CONTROL = re.compile(r"^(button|link|option|menuitem|textbox|combobox|searchbox|checkbox|radio|tab|url:|img|columnheader|spinbutton|navigation|banner)\b")

NUMBER = r"\d[\d.,]*"


class NotFound(ValueError):
    """The value is not on the page, or nothing tells it apart from the others."""


def words(line: str) -> str:
    """What a line says, without the role in front: `cell "0.89"` says 0.89."""
    m = re.match(r'^[a-z]+ "(.*)"(?: \[[^\]]*\])*(?::.*)?$', line)
    return (m.group(1) if m else re.sub(r"^[a-z]+(?: \[[^\]]*\])*: ", "", line)).strip()


def loose(text: str) -> str:
    """A text as a pattern in which the numbers may be other ones."""
    return re.sub(r"\d+", r"\\d+", re.escape(text))


def holes(pattern_or_text: str, values: dict[str, str], escaped: bool = False) -> str:
    """The values of this time become inputs again."""
    for name, value in sorted(values.items(), key=lambda kv: -len(kv[1])):
        if len(value) >= 3:
            for v in dict.fromkeys([loose(value), re.escape(value)] if escaped else [value]):
                pattern_or_text = pattern_or_text.replace(v, f"<<{name}>>")
    return pattern_or_text


def pattern_for(text: str, value: str, name: str, values: dict[str, str] | None = None) -> str:
    """A pattern that finds `value` on this page, and what is in its place on the next one."""
    return next(patterns(text, value, name, values))


def patterns(text: str, value: str, name: str, values: dict[str, str] | None = None) -> Iterator[str]:
    """All of them, the best one first. A second page can tell which one was only right for the first."""
    value, lines, values = " ".join(value.split()), text.splitlines(), values or {}
    if not value:
        raise NotFound("there is no text to look for")
    places = sorted((n for n, line in enumerate(lines) if value in line), key=lambda n: (words(lines[n]) != value, len(lines[n])))
    if not places:
        raise NotFound(f"the page does not say {value[:80]!r}")
    some = False
    for n in places:
        before, _, after = lines[n].partition(value)
        inside = r'[^"\n]+?' if '"' in after else r".+?"
        end = loose(after) + "$" if len(after) <= 40 else loose(after[:12])
        own = f"^{holes(loose(before), values, True)}(?P<{name}>{inside}){end}"
        marked: list[str] = []  # by a searched word that is marked in a text: it can be in any of the results
        ways = [own] if re.search(r"[^\W\d_]{2}", words(before + value).replace(value, "")) else []
        for back in range(1, 7):  # the label is in a line above it
            if n - back < 0:
                break
            label = lines[n - back]
            if re.search(r"[^\W\d_]{2}", words(label)) and not re.search(r"\d", words(label)) and not label.startswith("url:"):
                between = r"(?:.*\n)" + (f"{{{back - 1}}}" if back > 2 else "") if back > 1 else ""
                (marked if label in values.values() else ways).append(f"^{holes(loose(label), values, True)}\n{between}{own[1:]}")
        if re.search(r"\d", value) and re.search(r"[^\W\d_]{3}", words(value + after)):  # "2214 points": what comes after the number says what it is
            ways.append(f"^{holes(loose(before), values, True)}(?P<{name}>{re.sub(r'(?:[.,]?[0-9]+)+', lambda _: NUMBER, re.escape(value).replace(chr(92) + '.', '.'))}){loose(after)}$")
        for way in ways + marked:
            m = re.search(_filled(way, values), text, re.M)
            if m and m.group(name).strip() == value:
                some = True
                yield way
    if some:
        return
    raise NotFound(f"{value[:80]!r} is on the page, but no label near it says what it is")


def _filled(pattern: str, values: dict[str, str]) -> str:
    return re.sub(r"<<(\w+)>>", lambda m: re.escape(values.get(m.group(1), "")), pattern)


def proof(text: str, values: dict[str, str], before: str = "") -> str:
    """The line with which a site says that it is done, as a pattern. Empty when there is none. `before`: the page as it was earlier."""
    old = set(before.splitlines())
    for line in text.splitlines():
        said = words(line)
        if line in old or CONTROL.match(line) or not 6 <= len(said) <= 220 or not (m := SAYS_DONE.search(said)):
            continue
        if any(v and len(v) > 2 and v.lower() in m.group().lower() for v in values.values()):
            continue
        return holes(loose(said.strip("\u201c\u201d\"' ")), values, True)
    return ""
