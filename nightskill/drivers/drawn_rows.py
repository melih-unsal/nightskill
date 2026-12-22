"""The rows of a list its app draws itself, read from the screen.

Some lists and trees are on the accessibility bus, with their place, but their rows are not: a Java list whose app
draws its own pictures (Sweet Home 3D's furniture catalog) has no children, its tree has nameless ones. A person reads
the captions; so does this, with OCR, and each caption becomes a row a tool can click by its name. Nothing here knows
an app, and no model is asked."""

from __future__ import annotations

import re
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from .position_check import Box, Word, ocr_words

# Small interface text on pictures: at its own size OCR lost a third of the captions of a catalog. Larger, each way of
# reading still misses a short one now and then ("Bed" under a bed), never the same: the picture is read twice, at the
# same time, as (times larger, tesseract's page mode), and the second reading fills in what the first left out.
READINGS = ((4, "12"), (3, "11"))
SURE = 30.0
# The caption of a selected row stands on a colour. With no other caption beside it neither reading found it (a search
# with one result, selected), so both are also done with the backgrounds taken out. That turns the pictures into noise
# too, read as another word each time: only a word both of these found counts.
FLAT_OVER = 13
INK = 60  # how much darker than what is around it a point of a caption is
WORD_GAP = 0.65  # of the text's height: more than that between two words is another caption beside the first
MAX_ROWS = 80
_LETTERS = re.compile(r"[^\W_]")
_CUT = re.compile(r"[\s.…|]*(?:\.\.|…)$")


def captions(words: Iterable[Word], whole_lines: bool = False) -> list[tuple[str, Box]]:
    """The captions the words make, from the top left: words that follow each other closely on a line are one, unless
    the line is one row of a tree (whole_lines). A caption cut short ends with "...", however OCR read the dots."""
    lines: list[list[Word]] = []
    for w in sorted((w for w in words if w.text.strip()), key=lambda w: w.box[1] + w.box[3] / 2):
        middle = w.box[1] + w.box[3] / 2
        line = next((ln for ln in lines if abs(ln[0].box[1] + ln[0].box[3] / 2 - middle) <= max(
            ln[0].box[3], w.box[3]) * 0.7), None)
        if line is None:
            lines.append([w])
        else:
            line.append(w)
    out: list[tuple[str, Box]] = []
    for line in lines:
        line.sort(key=lambda w: w.box[0])
        height = sorted(w.box[3] for w in line)[len(line) // 2]
        group: list[Word] = []
        for w in line:
            last = group[-1] if group else None
            if last is not None and not whole_lines and (
                    w.box[0] - (last.box[0] + last.box[2]) > WORD_GAP * height or (
                        _CUT.search(last.text) and _LETTERS.search(w.text))):
                out.append(_caption(group))
                group = []
            group.append(w)
        out.append(_caption(group))
    return [(text, box) for text, box in out if len(_LETTERS.findall(text)) >= 3][:MAX_ROWS]


def _caption(group: list[Word]) -> tuple[str, Box]:
    # The rest of a picture beside a caption reads as a sign; "I" and "l" look the same: no word starts with "lr".
    text = re.sub(r"\bl(?=[bcdfghjkmnpqrstvwxz])", "I", re.sub(r"^[\W_]+(?=\w)", "", " ".join(w.text for w in group)))
    if _CUT.search(text):
        text = _CUT.sub("", text) + "..."
    x, y = min(w.box[0] for w in group), min(w.box[1] for w in group)
    return text, (x, y, max(w.box[0] + w.box[2] for w in group) - x, max(w.box[1] + w.box[3] for w in group) - y)


def numbered(rows: list[tuple[str, Box]]) -> list[tuple[str, Box]]:
    """Rows that read the same told apart: "Bed", "Bed (2)", "Bed (3)", in the order a person reads them."""
    seen: dict[str, int] = {}
    spelled: dict[str, str] = {}  # OCR loses a space now and then: "Cornersofa" is another "Corner sofa"
    for text, _ in rows:
        if (text.count(" "), text.endswith("...")) > (spelled.setdefault(plain(text), text).count(" "),
                                                      spelled[plain(text)].endswith("...")):
            spelled[plain(text)] = text
    out = []
    for text, box in rows:
        key = plain(text)
        seen[key] = seen.get(key, 0) + 1
        out.append((spelled[key] if seen[key] == 1 else f"{spelled[key]} ({seen[key]})", box))
    return out


def plain(text: str) -> str:
    return re.sub(r"[\W_]+", "", text).casefold()


def read_rows(image: Any, at: tuple[int, int], whole_lines: bool = False) -> list[tuple[str, Box]]:
    """The rows shown on a picture of the list (PIL) whose top left corner is at this place of the screen."""
    low, high = image.convert("L").getextrema()
    if high - low < 40:
        return []  # one flat colour: an empty list
    with ThreadPoolExecutor(2 * len(READINGS)) as pool:
        flat = _flat(image)
        words, second, bare, again = pool.map(lambda r: _reading(r[0], at, *r[1]), [
            (picture, reading) for picture in (image, flat) for reading in READINGS])
    agreed = [w for w in bare if len(_LETTERS.findall(w.text)) >= 3 and any(
        plain(w.text) == plain(o.text) and _touch(w.box, o.box) for o in again)]
    for more in (second, agreed):
        words = words + [w for w in more if not any(_touch(w.box, o.box) for o in words)]
    heights = sorted(w.box[3] for w in words if len(_LETTERS.findall(w.text)) >= 3)
    usual = heights[len(heights) // 2] if heights else 0  # a picture read as text is taller than the captions
    words = [w for w in words if w.box[3] <= 1.8 * usual]
    lines = _lines(image, at, words, usual)
    return numbered(captions(lines + [w for w in words if not any(_touch(w.box, o.box) for o in lines)], whole_lines))


def _lines(image: Any, at: tuple[int, int], words: list[Word], height: int) -> list[Word]:
    """The lines the captions are on, read once more without the pictures between them and without backgrounds, each
    caption for itself: the empty columns between two captions part them, and a caption alone on its line is read whole
    ("Sofa 2 seats" lost its 2, "TV stand" its TV)."""
    from PIL import Image

    tops: list[int] = []
    for w in sorted(words, key=lambda w: w.box[1]):
        if w.box[3] >= 0.7 * height and (not tops or w.box[1] - tops[-1] > height):
            tops.append(w.box[1])
    if not tops:
        return []
    pad, scale, flat = max(3, height // 3), READINGS[0][0], _flat(image)
    strip = height + 2 * pad
    found: list[tuple[Any, int, int]] = []  # the picture of a caption, its place in the list
    for top in tops:
        y = max(top - at[1] - pad, 0)
        line = _no_frame(flat.crop((0, y, image.width, min(y + strip, image.height))), height)
        found += [(line.crop((x0, 0, x1, line.height)), x0, y) for x0, x1 in _parts(line, height, WORD_GAP * height)]
    page = Image.new("L", (max((c.width for c, *_ in found), default=0) + 2 * strip, strip * len(found)), 255)
    for i, (part, *_) in enumerate(found):
        page.paste(part, (strip, i * strip))
    lines: dict[int, list[Word]] = {}
    for w in _reading(page, (0, 0), scale, "6") if found else []:
        lines.setdefault(min((w.box[1] + w.box[3] // 2) // strip, len(found) - 1), []).append(w)
    out = []
    for i, read in lines.items():
        text = " ".join(w.text for w in sorted(read, key=lambda w: w.box[0]))
        if len(_LETTERS.findall(text)) >= 3:
            part, x, y = found[i]
            out.append(Word(text, (at[0] + x, at[1] + y + pad, part.width, height)))
    return out


def _no_frame(line: Any, height: int) -> Any:
    """The line without the frame around a selected row, read as "|" or "}" and joining the captions beside it: what
    runs on longer than a letter does, down or across."""
    pixels, width = line.tobytes(), line.width
    for x in range(width):
        for start, end in _runs(pixels[x::width], 1.2 * height):
            line.paste(255, (x, start, x + 1, end))
    for y in range(line.height):
        for start, end in _runs(pixels[y * width:(y + 1) * width], 2 * height):
            line.paste(255, (start, y, end, y + 1))
    return line


def _runs(points: bytes, longer: float) -> list[tuple[int, int]]:
    out, start = [], 0
    for i, point in enumerate(points + b"\xff"):
        if point >= 255 - INK // 4:
            if i - start > longer:
                out.append((start, i))
            start = i + 1
    return out


def _parts(line: Any, height: int, gap: float) -> list[tuple[int, int]]:
    """Where something is drawn on a line, from left to right: parts with more than this many empty columns between."""
    pixels, width = line.tobytes(), line.width
    columns = [sum(p < 255 - INK for p in pixels[x::width]) for x in range(width)]
    for x, ink in enumerate(columns):  # a speck before a caption, left of a frame: no letter starts with so little
        if 0 < ink < 0.4 * height and not any(columns[max(x - round(gap), 0):x]) and not all(columns[x + 1:x + 3]):
            columns[x] = 0
            line.paste(255, (x, 0, x + 1, line.height))
    out: list[tuple[int, int]] = []
    for x, ink in enumerate(columns):
        if ink and out and x - out[-1][1] <= gap:
            out[-1] = (out[-1][0], x + 1)
        elif ink:
            out.append((x, x + 1))
    return [(max(x0 - 2, 0), min(x1 + 2, line.width)) for x0, x1 in out if x1 - x0 >= 2 * gap]


def _flat(image: Any) -> Any:
    """The picture with every background white: what differs from the colour around it is left, dark."""
    from PIL import ImageChops, ImageFilter

    grey = image.convert("L")
    return ImageChops.invert(ImageChops.difference(grey, grey.filter(ImageFilter.MedianFilter(FLAT_OVER))))


def _reading(image: Any, at: tuple[int, int], scale: int, mode: str) -> list[Word]:
    words = ocr_words(image.resize((image.width * scale, image.height * scale)), mode=mode, sure=SURE)
    return [Word(w.text, (at[0] + round(w.box[0] / scale), at[1] + round(w.box[1] / scale),
                          max(1, round(w.box[2] / scale)), max(1, round(w.box[3] / scale)))) for w in words or []]


def _touch(a: Box, b: Box) -> bool:
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def names_row(row: str, wanted: str) -> bool:
    """Whether the name asked for is this row: read without a space ("Airmattress"), or shown cut short by the app
    ("Air conditio..." for "Air conditioner")."""
    if plain(row) == plain(wanted):
        return True
    return row.endswith("...") and len(row) > 6 and plain(wanted).startswith(plain(row))
