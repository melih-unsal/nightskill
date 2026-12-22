"""xdotool, started once and kept open.

Starting it takes 14 ms, and a step of a tool needs it about six times (which window is in front, move the mouse,
click, type). `xdotool -` reads commands from its input, one per line, over one connection to the display: 0.2 ms each.

Two are open. xdotool remembers the windows that a command found, and sends the next key to the first of them, as an
event marked as sent by a program, which many apps ignore. So what finds windows never goes to the one that types.
"""

from __future__ import annotations

import os
import re
import select
import subprocess
import threading
import time

# The words a command line may have. Its script mode gives quotes, backslashes, $ and # a meaning of their own, and a
# letter that is not on the keyboard changes the key map: such a text is typed by an xdotool of its own, as before.
PLAIN = re.compile(r"[A-Za-z0-9_+.,:;=/@%^() -]+")
MARK = "getdisplaygeometry --shell"  # sent after each command: once its two lines are there, the answer is complete
END = re.compile(rb"HEIGHT=\d+")
FINDS = ("search", "getactivewindow", "getwindowfocus", "getmouselocation", "selectwindow")  # remembered windows
IDLE_S = 3.0  # then it starts anew: it reads the keyboard's layout only once, and you may change yours


class Xdotool:
    """run(...) as the command line does it: xdotool("click", "1")."""

    def __init__(self, command: tuple[str, ...] = ("xdotool", "-")) -> None:
        self.finder, self.hands = _Open(command), _Open(command)

    def run(self, args: tuple[str, ...], timeout: float = 10.0) -> str | None:
        """What the command prints. None when it was not sent: the caller starts an xdotool for it."""
        return (self.finder if any(a in FINDS for a in args[:1]) else self.hands).run(args, timeout)

    def close(self) -> None:
        self.finder.close()
        self.hands.close()


class _Open:
    def __init__(self, command: tuple[str, ...] = ("xdotool", "-")) -> None:
        self.command = command
        self._proc: subprocess.Popen | None = None
        self._display: str | None = None
        self._used = 0.0
        self._left = b""
        self._lock = threading.Lock()

    def run(self, args: tuple[str, ...], timeout: float = 10.0) -> str | None:
        if not args or not all(PLAIN.fullmatch(a) for a in args):
            return None
        line = " ".join(f"'{a}'" if " " in a or any(c in a for c in ";()") else a for a in args)
        with self._lock:
            if not self._ready():
                return None
            assert self._proc is not None and self._proc.stdin is not None
            try:
                self._proc.stdin.write(f"{line}\n{MARK}\n".encode())
                self._proc.stdin.flush()
            except OSError:  # it ended before it read the line
                self.close()
                return None
            try:
                return self._answer(time.monotonic() + timeout, args, timeout)
            finally:
                self._used = time.monotonic()

    def _ready(self) -> bool:
        display = os.environ.get("DISPLAY")
        if self._proc is not None and (self._proc.poll() is not None or self._display != display
                                       or time.monotonic() - self._used > IDLE_S):
            self.close()
        if self._proc is None:
            try:
                self._proc = subprocess.Popen(list(self.command), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                              stderr=subprocess.DEVNULL)
            except OSError:
                return False
            self._display, self._left = display, b""
        return True

    def _answer(self, deadline: float, args: tuple[str, ...], timeout: float) -> str:
        """The lines up to the end mark. A command the display refuses (a window that just closed) may end xdotool:
        what it printed so far is the answer, as from an xdotool of its own, and the command is not sent again."""
        assert self._proc is not None and self._proc.stdout is not None
        fd = self._proc.stdout.fileno()
        while True:
            lines = self._left.split(b"\n")
            for i, got in enumerate(lines[:-1]):
                if END.fullmatch(got):
                    self._left = b"\n".join(lines[i + 1:])
                    return "\n".join(x.decode(errors="replace") for x in lines[:max(0, i - 1)]).strip()
            wait = deadline - time.monotonic()
            if wait <= 0 or not select.select([fd], [], [], wait)[0]:
                self.close()
                raise subprocess.TimeoutExpired(["xdotool", *args], timeout)
            data = os.read(fd, 65536)
            if not data:
                out = self._left.decode(errors="replace").strip()
                self.close()
                return out
            self._left += data

    def close(self) -> None:
        proc, self._proc, self._left = self._proc, None, b""
        if proc is None:
            return
        for pipe in (proc.stdin, proc.stdout):
            try:
                if pipe is not None:
                    pipe.close()
            except OSError:
                pass
        proc.kill()
        proc.wait()
