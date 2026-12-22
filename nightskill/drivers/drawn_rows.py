"""The rows of a list its app draws itself, read from the screen.

Some lists and trees are on the accessibility bus, with their place, but their rows are not: a Java list whose app
draws its own pictures (Sweet Home 3D's furniture catalog) has no children, its tree has nameless ones. A person reads
the captions; so does this, with OCR, and each caption becomes a row a tool can click by its name. Nothing here knows
an app, and no model is asked."""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

from .position_check import Box, Word, ocr_words

SCALE = 3  # small interface text: at its own size a third of the captions lost their last word, at 3 times almost none
WORD_GAP = 0.8  # of the text's height: more than that between two words is another caption beside the first
MAX_ROWS = 80
_LETTERS = re.compile(r"[^\W_]")
_CUT = re.compile(r"[\s.…]*(?:\.\.|…)$")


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
        height = max(w.box[3] for w in line)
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
    text = " ".join(w.text for w in group)
    if _CUT.search(text):
        text = _CUT.sub("", text) + "..."
    x, y = min(w.box[0] for w in group), min(w.box[1] for w in group)
    return text, (x, y, max(w.box[0] + w.box[2] for w in group) - x, max(w.box[1] + w.box[3] for w in group) - y)


def numbered(rows: list[tuple[str, Box]]) -> list[tuple[str, Box]]:
    """Rows that read the same told apart: "Bed", "Bed (2)", "Bed (3)", in the order a person reads them."""
    seen: dict[str, int] = {}
    out = []
    for text, box in rows:
        seen[text] = seen.get(text, 0) + 1
        out.append((text if seen[text] == 1 else f"{text} ({seen[text]})", box))
    return out


def read_rows(image: Any, at: tuple[int, int], whole_lines: bool = False) -> list[tuple[str, Box]]:
    """The rows shown on a picture of the list (PIL) whose top left corner is at this place of the screen."""
    low, high = image.convert("L").getextrema()
    if high - low < 40:
        return []  # one flat colour: an empty list
    words = ocr_words(image.resize((image.width * SCALE, image.height * SCALE)))
    placed = [Word(w.text, (at[0] + round(w.box[0] / SCALE), at[1] + round(w.box[1] / SCALE),
                            max(1, round(w.box[2] / SCALE)), max(1, round(w.box[3] / SCALE)))) for w in words or []]
    return numbered(captions(placed, whole_lines))


def names_row(row: str, wanted: str) -> bool:
    """Whether the full name asked for is this row, which the app shows cut short ("Air conditio...")."""
    return row.endswith("...") and len(row) > 6 and wanted.strip().casefold().startswith(row[:-3].strip().casefold())
