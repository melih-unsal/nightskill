"""Sample files a run can open, on the machine that runs the app.

A task that opens a file ("open the photo at ~/Downloads/cat.png") cannot be learned or tested without a file to
open, and a black or empty image shows no edit. The slot daemon writes these files before it starts or resets an
app (and removes what was saved next to them), and the planner and codegen are told their paths: groups open them
as example values, and the generated tests of an "open" or "export" tool use them too. Paths are the same on the host and in a Linux sandbox (the temp folder).
"""

from __future__ import annotations

import tempfile
from pathlib import Path

PHOTO = "photo.png"
NOTES = "notes.txt"
PHOTO_SIZE = (640, 400)
NOTES_TEXT = "Shopping list\napples\nbread\nmilk\n"


def samples_dir() -> Path:
    return Path(tempfile.gettempdir()) / "nightskill-samples"


def photo() -> bytes:
    """A 640x400 picture with a sky, a sun, a hill and a house: every edit (invert, rotate, flip, crop) shows."""
    import io

    from PIL import Image, ImageDraw

    w, h = PHOTO_SIZE
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):  # a sky from deep blue at the top to light blue at the horizon
        t = y / h
        d.line([(0, y), (w, y)], fill=(int(40 + 120 * t), int(90 + 120 * t), int(200 + 50 * t)))
    d.ellipse([470, 40, 570, 140], fill=(255, 205, 40))  # the sun, top right
    d.ellipse([-120, 250, 420, 560], fill=(60, 160, 70))  # a hill, bottom left
    d.rectangle([420, 250, 600, 400], fill=(80, 140, 60))
    d.rectangle([140, 210, 280, 320], fill=(200, 70, 60))  # a red house with a dark roof and a yellow door
    d.polygon([(125, 215), (210, 150), (295, 215)], fill=(90, 50, 40))
    d.rectangle([195, 260, 225, 320], fill=(250, 220, 90))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def ensure() -> Path:
    """Writes the sample files when they are missing or changed (an export over the photo), removes everything else
    in the folder, and returns it. A file an earlier test exported would make the next export ask "Replace?", and
    the tool that never saw that question would stop at it."""
    import shutil

    d = samples_dir()
    d.mkdir(parents=True, exist_ok=True)
    want = {PHOTO: photo(), NOTES: NOTES_TEXT.encode()}
    for p in d.iterdir():
        if p.name not in want:
            shutil.rmtree(p, ignore_errors=True) if p.is_dir() and not p.is_symlink() else p.unlink(missing_ok=True)
    for name, data in want.items():
        p = d / name
        if not p.exists() or p.read_bytes() != data:
            p.write_bytes(data)
    return d


def describe() -> str:
    """The sample files for a prompt: where they are and what they hold."""
    d = samples_dir()
    w, h = PHOTO_SIZE
    return (f"- {d / PHOTO}: a {w}x{h} PNG picture (a sky, a yellow sun, a green hill, a red house)\n"
            f"- {d / NOTES}: a short text file (a shopping list)\n"
            f"Save or export results under a new name in the same folder, such as {d / 'result.png'}.")
