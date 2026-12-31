"""The buttons of a toolbar the app draws itself and tells the accessibility tree nothing about.

PDF Studio Viewer's ribbon (Layout, Left, Right, Search) is only a picture: the tree starts under it, so a learner found
no way to turn a page. A person reads the captions and clicks them. So does this, with OCR, and only in the strip between
the top of the window and the first control the tree knows: text further down is a document, not a control.
"""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from .position_check import Box, Word, norm, ocr_words

LEAST_HEIGHT = 24  # a strip less high than a button holds none
MOST_OF_WINDOW = 0.45
LEAST_LABELS = 3  # one or two words are a title, not a toolbar
_LETTERS = re.compile(r"[^\W\d_]{3,}")


def strip(window: Box, known: list[Box]) -> Box | None:
    """The part of the window above every control the tree knows, None when there is no room for a button."""
    x, y, w, h = window
    tops = [b[1] for b in known if b[2] > 0 and b[3] > 0 and y - 2 <= b[1] < y + h and x - 2 <= b[0] < x + w]
    if not tops or not LEAST_HEIGHT <= min(tops) - y <= h * MOST_OF_WINDOW:
        return None
    return x, y, w, min(tops) - y


def read_labels(image: Any, at: tuple[int, int], least: int = LEAST_LABELS) -> list[tuple[str, Box]]:
    """The captions on the picture with their places on the screen, from the top down. A word counts when two readings
    agree on it: icons read as letters come out differently each time. White on a dark tab is read turned round."""
    from PIL import ImageOps

    grey = image.convert("L")
    turned = ImageOps.invert(grey)
    with ThreadPoolExecutor(4) as pool:
        first, second, third, fourth = pool.map(lambda a: _words(*a), [(image, at, 2), (image, at, 3), (turned, at, 2), (turned, at, 3)])
    words = _agreed(first, second)
    words += [w for w in [*_agreed(third, fourth), *_on_dark(third, first, grey, at)] if not any(_over(w.box, o.box) for o in words)]
    out: list[tuple[str, Box]] = []
    for text, box in _in_rows(_two_lines(_lines(words))):
        if _LETTERS.search(text) and all(text != t for t, _ in out):
            out.append((text, box))
    return out if len(out) >= least else []


def read_lines(image: Any, told: list[str], covers: list[Box] | None = None) -> list[str]:
    """The lines of text on the picture that the accessibility tree does not tell, from the top down; without what
    stands on the boxes in `covers`."""
    rows: list[list[Word]] = []
    for w in sorted(_words(image, (0, 0), 2), key=lambda w: w.box[1] + w.box[3] / 2):
        middle, across = w.box[1] + w.box[3] / 2, w.box[0] + w.box[2] / 2
        if any(x <= across < x + bw and y <= middle < y + bh for x, y, bw, bh in covers or []):
            continue
        if rows and abs(middle - (rows[-1][0].box[1] + rows[-1][0].box[3] / 2)) <= max(4, rows[-1][0].box[3] * 0.4):
            rows[-1].append(w)
        else:
            rows.append([w])
    known = [n for t in told if (n := norm(t))]
    lines = [" ".join(w.text for w in sorted(row, key=lambda w: w.box[0])) for row in rows]
    return [line for line in lines if len(n := norm(line)) > 1 and not any(n in k for k in known)]


def _words(image: Any, at: tuple[int, int], scale: int) -> list[Word]:
    words = ocr_words(image.resize((image.width * scale, image.height * scale)), mode="11", sure=40) or []
    return [Word(w.text, (at[0] + w.box[0] // scale, at[1] + w.box[1] // scale, max(1, w.box[2] // scale), max(1, w.box[3] // scale)))
            for w in words]


def _agreed(one: list[Word], other: list[Word]) -> list[Word]:
    return [w for w in one if len(norm(w.text)) > 1 and any(norm(o.text) == norm(w.text) and _over(w.box, o.box) for o in other)]


def _on_dark(turned: list[Word], plain: list[Word], grey: Any, at: tuple[int, int]) -> list[Word]:
    """White words on a dark tab that both readings saw, one letter apart at most: turned round is how they are read right."""
    from PIL import ImageStat

    def dark(b: Box) -> bool:
        x, y = b[0] - at[0], b[1] - at[1]
        return ImageStat.Stat(grey.crop((x, y, x + b[2], y + b[3]))).median[0] < 140

    def near(a: str, b: str) -> bool:
        return len(a) == len(b) > 2 and sum(p != q for p, q in zip(a, b)) <= 1
    return [w for w in turned if any(near(norm(w.text), norm(o.text)) and _over(w.box, o.box) for o in plain) and dark(w.box)]


def _in_rows(captions: list[tuple[str, Box]]) -> list[tuple[str, Box]]:
    """As they are read: row by row, from the left. Letters of one row do not all start at the same height."""
    rows: list[list[tuple[str, Box]]] = []
    for c in sorted(captions, key=lambda c: c[1][1]):
        if rows and c[1][1] - rows[-1][0][1][1] <= 5:
            rows[-1].append(c)
        else:
            rows.append([c])
    return [c for row in rows for c in sorted(row, key=lambda c: c[1][0])]


def _over(a: Box, b: Box) -> bool:
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def _join(a: tuple[str, Box], b: tuple[str, Box]) -> tuple[str, Box]:
    (x, y, w, h), (bx, by, bw, bh) = a[1], b[1]
    left, top = min(x, bx), min(y, by)
    return f"{a[0]} {b[0]}", (left, top, max(x + w, bx + bw) - left, max(y + h, by + bh) - top)


def _lines(words: list[Word]) -> list[tuple[str, Box]]:
    """Words next to each other are one caption: the space between them is less than a letter is high."""
    out: list[tuple[str, Box]] = []
    for w in sorted(words, key=lambda w: w.box[0]):
        for i, (_, (x, y, width, height)) in enumerate(out):
            if abs((y + height / 2) - (w.box[1] + w.box[3] / 2)) < 5 and -2 <= w.box[0] - (x + width) <= 9:
                out[i] = _join(out[i], (w.text, w.box))
                break
        else:
            out.append((w.text, w.box))
    return out


def _two_lines(captions: list[tuple[str, Box]]) -> list[tuple[str, Box]]:
    """A caption under a large icon goes on in a second line, centred under the first ("Highlight" over "Text")."""
    out: list[tuple[str, Box]] = []
    for text, box in sorted(captions, key=lambda c: c[1][1]):
        for i, (_, (x, y, w, h)) in enumerate(out):
            if 0 <= box[1] - (y + h) <= 8 and abs((x + w / 2) - (box[0] + box[2] / 2)) <= 4:
                out[i] = _join(out[i], (text, box))
                break
        else:
            out.append((text, box))
    return out
