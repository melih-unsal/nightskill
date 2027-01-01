"""Sample files a run can open, on the machine that runs the app.

A task that opens a file ("open the photo at ~/Downloads/cat.png") cannot be learned or tested without a file to
open, and a black or empty image shows no edit. The slot daemon writes these files before it starts or resets an
app (and removes what was saved next to them), and the planner and codegen are told their paths: groups open them
as example values, and the generated tests of an "open" or "export" tool use them too. Paths are the same on the host and in a Linux sandbox (the temp folder).
"""

from __future__ import annotations

import os
import re
import shutil
import tempfile
from pathlib import Path

PHOTO = "photo.png"
NOTES = "notes.txt"
SOUND = "sound.wav"
PHOTO_SIZE = (640, 400)
NOTES_TEXT = "Shopping list\napples\nbread\nmilk\n"


# The app's own example file (agents/working_file.py): kept in the run's data, and copied into this folder of the app's home
# before every start, so what a tool or a test did to it is gone.
WORKING = "nightskill"
EXAMPLE = "example"
LOCKED = ".locked"
PASSWORD = "nightskill-example-1"  # noqa: S105 - of an example file with nothing in it


def _kept(app: str) -> Path | None:
    top = os.environ.get("NIGHTSKILL_WORKING_FILES", "")
    return Path(top) / re.sub(r"[^\w.-]", "_", app) if top and app else None


def working_file(app: str) -> Path | None:
    """The example file kept for the app; None when there is none, or when this is no learning run."""
    folder = _kept(app)
    return next((p for p in sorted(folder.iterdir()) if p.is_file() and p.name != LOCKED), None) if folder and folder.is_dir() else None


def locked(app: str) -> bool:
    """Whether the example file asks for PASSWORD when it is opened."""
    folder = _kept(app)
    return bool(folder and (folder / LOCKED).exists())


def keep_working(app: str, path: Path, password: bool = False) -> Path:
    folder = _kept(app)
    if folder is None:
        raise ValueError("NIGHTSKILL_WORKING_FILES is not set")
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    if password:
        (folder / LOCKED).touch()
    return Path(shutil.copy2(path, folder / path.name))


def fresh_working(app: str, home: Path) -> Path | None:
    """Puts a new copy of the example file into the app's home and says where it is."""
    kept = working_file(app)
    if kept is None:
        return None
    folder = home / WORKING
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    return Path(shutil.copy2(kept, folder / kept.name))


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


def sound() -> bytes:
    """One second of a 440 Hz tone that gets louder and softer, with a title and an artist: a player, an editor and a tag editor
    each have something to show."""
    import math
    import struct

    rate = 22050
    wave = b"".join(struct.pack("<h", int(12000 * math.sin(math.pi * n / rate) * math.sin(2 * math.pi * 440 * n / rate))) for n in range(rate))
    info = b"INFO"
    for key, text in ((b"INAM", b"Example tone\0\0"), (b"IART", b"Example artist\0\0")):  # an even length
        info += key + struct.pack("<I", len(text)) + text
    body = (b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16) + b"data" + struct.pack("<I", len(wave)) + wave
            + b"LIST" + struct.pack("<I", len(info)) + info)
    return b"RIFF" + struct.pack("<I", len(body)) + body


def ensure(app: str = "") -> Path:
    """Writes the sample files when they are missing or changed (an export over the photo), removes everything else
    in the folder, and returns it. A file an earlier test exported would make the next export ask "Replace?", and
    the tool that never saw that question would stop at it. The second private desktop of a run removes nothing: the
    first one may be testing an export there right now."""
    d = samples_dir()
    d.mkdir(parents=True, exist_ok=True)
    want = {PHOTO: photo(), NOTES: NOTES_TEXT.encode(), SOUND: sound()}
    if own := working_file(app):
        want[own.name] = own.read_bytes()
    for p in d.iterdir():
        if p.name not in want and not os.environ.get("NIGHTSKILL_SECOND_DESKTOP"):
            shutil.rmtree(p, ignore_errors=True) if p.is_dir() and not p.is_symlink() else p.unlink(missing_ok=True)
    for name, data in want.items():
        p = d / name
        if not p.exists() or p.read_bytes() != data:
            p.write_bytes(data)
    return d


def describe(app: str = "") -> str:
    """The sample files for a prompt: where they are and what they hold."""
    d = samples_dir()
    w, h = PHOTO_SIZE
    return (f"- {d / PHOTO}: a {w}x{h} PNG picture (a sky, a yellow sun, a green hill, a red house)\n"
            f"- {d / NOTES}: a short text file (a shopping list)\n"
            f"- {d / SOUND}: a sound of one second (title 'Example tone', artist 'Example artist')\n"
            + (f"- {d / own.name}: a file of this app, the same as the one it opens with: use it to open, import or merge one"
               + (f" (its password: {PASSWORD})" if locked(app) else "") + "\n" if (own := working_file(app)) else "") +
            f"Save or export results under a new name in the same folder, such as {d / 'result.png'}.")
