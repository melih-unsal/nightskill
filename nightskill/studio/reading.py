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

BARE = re.compile(r"^(superscript|subscript|row|rowgroup|cell|table|list|listitem|link|group|figure|text|paragraph|generic|strong|emphasis|time|code|separator|status|alert|dialog|main|article|"
                  r"region|form|search|menu|heading|complementary|contentinfo|definition|term|note|blockquote|caption|insertion|deletion|mark)(?: \[[^\]]*\])*:?$")  # a role that says nothing

NUMBER = r"\d[\d.,]*"
WHOLE = r"(?:\d{1,3}(?:[ \u00a0\u202f]\d{3})+|\d(?:[\d.,]*\d)?)"  # also with spaces for the thousands
NOTES = r"(?: ?\[[^\]\"\n]*\]| ?\([^()\"\n]*\))*"  # the [3] of a footnote, or (province)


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


def under(heading: str, name: str, shape: str) -> str:
    """The first cell under a heading, when it has this shape. The heading has a row of a table for itself or begins one. What the
    rows in between are called does not matter. The head of a table with several columns is none: there the first number can be of another one."""
    said = r"\s+".join(re.escape(w) for w in re.findall(r"[^\W_]+", heading))
    head = rf'(?:column|row)header "[^\w"\n]*(?i:{said})[:*]?(?: ?[(\[][^"\n]*)?"'
    return rf'^row\b.*\n{head}\n(?:(?!columnheader|cell).*\n){{0,40}}?cell(?: "|\n(?:(?!row|cell).*\n){{0,4}}?(?:link ")?)(?!url:|img )(?P<{name}>{shape}){NOTES}"?$'


def headings(lines: list[str], n: int) -> list[str]:
    """The heading over line n, and the head of its row: without a year or a note in brackets."""
    out = []
    for k in range(n - 1, max(0, n - 40), -1):
        if (m := re.match(r'(column|row)header "(.*)"$', lines[k])) and lines[k - 1].startswith("row"):
            said = re.sub(r"\s*[(\[].*", "", m.group(2)).strip(" :*\u2022")
            if re.search(r"[^\W\d_]{2}", said) and not re.search(r"\d", said):
                out.append(said)
        if lines[k].startswith("columnheader"):
            break
    return out[-1:] + out[:-1]


def likely(text: str, names: list[str]) -> str:
    """What stands on a page where a person would look for one of these names: under its heading in a table, or next to its label."""
    lines = [line for line in text.splitlines() if not line.startswith(("url:", "img"))]
    for name in names:
        if not (found := re.findall(r"[^\W_]+", name)):
            continue
        for shape in (WHOLE, r'[^"\n]+?'):
            if m := re.search(under(name, "it", shape), text, re.M):
                return m.group("it").strip()
        said = r"\s+".join(map(re.escape, found))
        for n, line in enumerate(lines):
            if CONTROL.match(line) or not (m := re.fullmatch(rf"(?i:{said})(?: ?\([^()]*\))?\s*(:?)\s*(.*)", words(line))):
                continue
            after = m.group(2) if m.group(1) else "" if m.group(2) else None
            if after is None or m.group(1) and not after:
                after = words(lines[n + 1]) if n + 1 < len(lines) and not CONTROL.match(lines[n + 1]) else ""
            if 0 < len(after) <= 120 and not BARE.match(after) and not re.fullmatch(r"[(\[].*[)\]]?", after):
                return after
    return ""


def on_both(one: str, other: str, names: list[str], known: str) -> tuple[str, str, str] | None:
    """(heading, value here, value there) for a heading with a value under it on both pages, when the one here is not `known`."""
    for name in names:
        for shape in (WHOLE, r'[^"\n]+?') if re.findall(r"[^\W_]+", name) else ():
            here, there = (re.search(under(name, "it", shape), text, re.M) for text in (one, other))
            if here and there and here.group("it").strip() != known:
                return name, here.group("it").strip(), there.group("it").strip()
    return None


def pattern_for(text: str, value: str, name: str, values: dict[str, str] | None = None, general: bool = False) -> str:
    """A pattern that finds `value` on this page, and what is in its place on the next one. `general`: by the heading over it before the
    words next to it, for a page where those words were others than the first time."""
    ways = list(patterns(text, value, name, values))
    return next((w for w in ways if general and w.startswith(r"^row\b")), ways[0])


def patterns(text: str, value: str, name: str, values: dict[str, str] | None = None) -> Iterator[str]:
    """All of them, the best one first. A second page can tell which one was only right for the first."""
    value, lines, values = " ".join(value.split()), text.splitlines(), values or {}
    if not value:
        raise NotFound("there is no text to look for")
    places = sorted((n for n, line in enumerate(lines) if value in line), key=lambda n: (words(lines[n]) != value, len(lines[n])))
    if not places:
        raise NotFound(f"the page does not say {value[:80]!r}")
    some, said = False, []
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
            if not BARE.match(label) and re.search(r"[^\W\d_]{2}", words(label)) and not re.search(r"\d", words(label)) and not label.startswith(("url:", "img")):
                between = r"(?:.*\n)" + (f"{{{back - 1}}}" if back > 2 else "") if back > 1 else ""
                (marked if label in values.values() else ways).append(f"^{holes(loose(label), values, True)}\n{between}{own[1:]}")
        if re.search(r"\d", value) and re.search(r"[^\W\d_]{3}", words(value + after)):  # "2214 points": what comes after the number says what it is
            ways.append(f"^{holes(loose(before), values, True)}(?P<{name}>{re.sub(r'(?:[.,]?[0-9]+)+', lambda _: NUMBER, re.escape(value).replace(chr(92) + '.', '.'))}){loose(after)}$")
        for way in ways + marked:
            m = re.search(_filled(way, values), text, re.M)
            if m and m.group(name).strip() == value:
                some = True
                said.append(way)
                yield way
    for n in places:  # last: under its heading, whatever its row is called
        for heading in [name, *headings(lines, n)]:
            way = under(heading, name, WHOLE if re.fullmatch(WHOLE, value) else r'[^"\n]+?')
            if (m := re.search(way, text, re.M)) and m.group(name).strip() == value:
                some = True
                yield way
    if some:
        for way in said:  # what is next to it is an entry of a list itself, such as the title of a book: the first one of its kind
            if (first := same_kind(way, value, name)) and (m := re.search(first, text, re.M)) and m.group(name).strip() == value:
                yield first
        return
    raise NotFound(f"{value[:80]!r} is on the page, but no label near it says what it is")


def same_kind(pattern: str, value: str, name: str) -> str:
    """The pattern with any link, picture or heading as the line above, and a value that looks like this one. Empty when the line above is something else."""
    m = re.match(r'\^(link|img|heading)\\ "[^"\n]*"([^"\n]*\n)', pattern)
    if not m or "<<" in m.group() or not re.search(r"\d", value):
        return ""
    shape = re.sub(r"\d(?:[\d.,]*\d)?", lambda _: WHOLE, re.escape(value).replace("\\.", ".").replace("\\,", ","))
    return re.sub(rf"\(\?P<{name}>.*?\)(?=[^)]*$)", lambda _: f"(?P<{name}>{shape})", f'^{m.group(1)} "[^"\n]*"{m.group(2)}{pattern[m.end():]}')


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
