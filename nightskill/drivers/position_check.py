"""A self check of the positions an accessibility API reports, against where the screen shows the controls.

A toolkit's bridge to the accessibility bus can report every position of a window off by the same amount: the Java
ATK wrapper reported its menu items one menu bar too high and its windows' controls from 0,0 of the screen instead
of from the window. A click at a reported position then lands on another control, and nothing says so. Qt, Electron
and Wine bridges can have bugs of their own like that, so a window's reported boxes are checked once against the
screen: the controls that show their name as text (buttons, labels, menu items) are looked up by OCR, and when most
of them are drawn off their box by one shift, the whole window is moved by it.

The check is careful not to move what is right: only short names that show once on the screen and once in the tree
count, a text only has to lie inside its control's box (a menu item's text is left of its middle, a button's in it),
at least three must agree on one shift, more than half of all matches must, and a shift that leaves the controls
right where they are reported (GTK, already corrected Java) is no shift.
"""

from __future__ import annotations

import io
import math
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from typing import Any, Iterable

Box = tuple[int, int, int, int]  # x, y, width, height in screen pixels

MIN_AGREE = 3  # fewer matches that agree on a shift prove nothing: two labels can be off by chance
TOLERANCE = 3  # pixels: OCR boxes are tight around the ink, reported boxes can be a pixel or two short
MAX_BOX_HEIGHT = 60  # a taller box (a pane, a page) says nothing about where its text is
MAX_WORDS = 4
MAX_MATCHES = 40  # plenty to agree on, and the search over them stays a few milliseconds
MIN_CHARS, MAX_CHARS = 3, 24
MIN_CONFIDENCE = 60.0
# Roles whose name is drawn as their text. A combo box shows its value and an icon button only has a tooltip.
TEXT_SHOWN_ROLES = {"push button", "button", "toggle button", "menu item", "check menu item", "radio menu item", "menu",
                    "label", "page tab", "check box", "radio button", "heading", "static", "link"}
ENV_SWITCH = "NIGHTSKILL_POSITION_CHECK"
_NOT_ALNUM = re.compile(r"[^0-9a-z]+")


@dataclass(frozen=True)
class Word:
    """A word OCR read on the screen, with its box in screen pixels."""

    text: str
    box: Box


@dataclass(frozen=True)
class Verdict:
    """What the check found: the shift to add to every reported box (None: change nothing), how many controls were
    found on the screen, how many of them agree on the shift, and whether they showed the reported boxes are right
    (not only that there were too few, or that they disagree)."""

    shift: tuple[int, int] | None
    matches: int
    agree: int
    right: bool = False


def enabled() -> bool:
    return (os.environ.get(ENV_SWITCH) or "").strip().lower() not in ("0", "off", "false", "no")


def norm(text: str) -> str:
    """A name as OCR would read it: case, spaces and punctuation do not count ("Save As..." is "saveas")."""
    return _NOT_ALNUM.sub("", text.casefold())


def usable_name(name: str) -> bool:
    n = norm(name)
    return MIN_CHARS <= len(n) <= MAX_CHARS and len(name.split()) <= MAX_WORDS and any(c.isalpha() for c in n)


def phrases(words: Iterable[Word]) -> list[tuple[str, Box]]:
    """Every run of up to MAX_WORDS words that follow each other on one line, as (normalized text, box): a name
    of two words ("Open example") is read as two words."""
    ws = [w for w in words if norm(w.text) and w.box[2] > 0 and w.box[3] > 0]

    def next_on_line(w: Word) -> Word | None:
        x, y, bw, bh = w.box
        best = None
        for o in ws:
            ox, oy, ow, oh = o.box
            gap = ox - (x + bw)
            if o is w or gap < -1 or gap > 1.5 * max(bh, oh, 8):
                continue
            if abs((oy + oh / 2) - (y + bh / 2)) > max(bh, oh) / 2:
                continue
            if best is None or ox < best.box[0]:
                best = o
        return best

    following = {id(w): next_on_line(w) for w in ws}
    out = []
    for w in ws:
        text, box, cur = norm(w.text), w.box, w
        out.append((text, box))
        for _ in range(MAX_WORDS - 1):
            nxt = following[id(cur)]
            if nxt is None:
                break
            text += norm(nxt.text)
            x0, y0 = min(box[0], nxt.box[0]), min(box[1], nxt.box[1])
            x1 = max(box[0] + box[2], nxt.box[0] + nxt.box[2])
            y1 = max(box[1] + box[3], nxt.box[1] + nxt.box[3])
            box, cur = (x0, y0, x1 - x0, y1 - y0), nxt
            out.append((text, box))
    return out


def _on_screen(box: Box, screen: tuple[int, int]) -> bool:
    x, y, w, h = box
    return w > 0 and h > 0 and x >= 0 and y >= 0 and x + w <= screen[0] and y + h <= screen[1]


def check_positions(controls: Iterable[tuple[str, Box]], words: Iterable[Word], screen: tuple[int, int]) -> Verdict:
    """The shift that puts the controls' reported boxes where the screen shows their names, or no shift.

    `controls` are (name, reported box) of the controls of one window that show their name as text. Each name that
    is short, given to one control only and read once on the screen is a match. A match does not say where in its
    box a text sits, only that the text is inside the box: it allows a range of shifts in x and in y (a menu item's
    box holds its text with room to spare on the right). The shift taken is the one most matches allow; when no
    shift (0, 0) is allowed by as many, or by half as many, the positions are right and nothing changes."""
    ctrl = [(n, b) for n, b in controls if usable_name(n) and _on_screen(b, screen) and b[3] <= MAX_BOX_HEIGHT]
    counts: dict[str, int] = {}
    for n, _ in ctrl:
        counts[norm(n)] = counts.get(norm(n), 0) + 1
    seen: dict[str, list[Box]] = {}
    for text, box in phrases(words):
        if text in counts:
            seen.setdefault(text, []).append(box)
    # Per match: the shifts that put the text inside the box, and the shift that centers it.
    ranges: list[tuple[int, int, int, int]] = []
    centers: list[tuple[float, float]] = []
    for n, (bx, by, bw, bh) in ctrl:
        key = norm(n)
        if counts[key] != 1 or len(seen.get(key, [])) != 1:
            continue
        wx, wy, ww, wh = seen[key][0]
        # Across, the whole text is inside the box. Down, the whole text too, or else its middle near the box's
        # middle: OCR boxes are often too tall (GIMP's "Current layer only" reads 26 px high in a 19 px check box),
        # and a tall label can hold its text at the top.
        rx = (wx + ww - (bx + bw) - TOLERANCE, wx - bx + TOLERANCE)
        if rx[0] > rx[1]:
            continue  # the text is wider than the box: not the control's own text
        inside = (wy + wh - (by + bh) - TOLERANCE, wy - by + TOLERANCE)
        off, room = wy + wh / 2 - (by + bh / 2), max(TOLERANCE + 1, bh / 4)
        middle = (math.ceil(off - room), math.floor(off + room))
        ry = middle if inside[0] > inside[1] else (min(inside[0], middle[0]), max(inside[1], middle[1]))
        ranges.append((*rx, *ry))
        centers.append((wx + ww / 2 - (bx + bw / 2), wy + wh / 2 - (by + bh / 2)))
        if len(ranges) >= MAX_MATCHES:
            break
    if len(ranges) < MIN_AGREE:
        return Verdict(None, len(ranges), 0)

    def allowed(dx: int, dy: int) -> list[int]:
        return [i for i, r in enumerate(ranges) if r[0] <= dx <= r[1] and r[2] <= dy <= r[3]]

    # The shift most matches allow is at a corner of the ranges: try every left and right edge with every top and
    # bottom edge, and no shift first, so a tie goes to the positions as reported.
    xs = sorted({0, *(r[0] for r in ranges), *(r[1] for r in ranges)})
    ys = sorted({0, *(r[2] for r in ranges), *(r[3] for r in ranges)})
    zero = allowed(0, 0)
    best = zero
    for dx in xs:
        for dy in ys:
            hit = allowed(dx, dy)
            if len(hit) > len(best):
                best = hit
    agree = len(best)
    if agree < MIN_AGREE or agree * 2 <= len(ranges):
        return Verdict(None, len(ranges), agree)
    if len(zero) * 2 >= agree:
        return Verdict(None, len(ranges), agree, right=len(zero) == agree)
    shift = []
    for axis in (0, 1):
        lo = max(ranges[i][2 * axis] for i in best)
        hi = min(ranges[i][2 * axis + 1] for i in best)
        if lo <= 0 <= hi:
            shift.append(0)  # right on this axis: a menu's items can be off in y only
            continue
        # Texts sit near the middle of their boxes, mostly. Only the boxes that fit their text closest say where:
        # a menu item's text is far left of its middle, a menu bar title's is right in it.
        room = {i: ranges[i][2 * axis + 1] - ranges[i][2 * axis] for i in best}
        tight = [i for i in best if room[i] <= 2 * min(room.values()) + 2]
        mid = sum(centers[i][axis] for i in tight) / len(tight)
        shift.append(round(min(max(mid, lo), hi)))
    if max(abs(shift[0]), abs(shift[1])) <= TOLERANCE:
        return Verdict(None, len(ranges), agree, right=True)
    return Verdict((shift[0], shift[1]), len(ranges), agree)


def position_shift(controls: Iterable[tuple[str, Box]], words: Iterable[Word], screen: tuple[int, int]) -> tuple[
        int, int] | None:
    return check_positions(controls, words, screen).shift


def parse_tsv(tsv: str, scale: float = 1.0, origin: tuple[int, int] = (0, 0),
              sure: float = MIN_CONFIDENCE) -> list[Word]:
    """The words of tesseract's TSV output (image_to_data), in screen pixels."""
    words = []
    for line in tsv.splitlines()[1:]:
        cols = line.split("\t")
        if len(cols) < 12 or cols[0] != "5" or not cols[11].strip():
            continue
        try:
            left, top, width, height = (int(c) for c in cols[6:10])
            conf = float(cols[10])
        except ValueError:
            continue
        if conf < sure:
            continue
        words.append(Word(cols[11].strip(), (round(left / scale) + origin[0], round(top / scale) + origin[1],
                                              max(1, round(width / scale)), max(1, round(height / scale)))))
    return words


def ocr_words(image: Any, timeout: float = 20.0, mode: str = "11", sure: float = MIN_CONFIDENCE) -> list[Word] | None:
    """The words on a screenshot (a PIL image), or None when there is no tesseract to read them."""
    exe = shutil.which("tesseract")
    if exe is None or image is None:
        return None
    buf = io.BytesIO()
    image.convert("L").save(buf, format="PNG")
    # One thread: a check runs inside a snapshot, beside the app and other slots' desktops on the same machine.
    env = {**os.environ, "OMP_THREAD_LIMIT": "1"}
    try:
        out = subprocess.run([exe, "stdin", "stdout", "--psm", mode, "tsv"], input=buf.getvalue(), capture_output=True,
                             timeout=timeout, env=env, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0:
        return None
    return parse_tsv(out.stdout.decode("utf-8", "replace"), sure=sure)
