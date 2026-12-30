"""Runs a learned tool once for each row of a table: `nightskill run add_expense --from expenses.csv`.

No model is asked. A row goes through the app's own runtime, so its policy and audit log hold, and one process
runs them all, so the app stays open between them.

A row must not be entered twice. So a note is written to a journal beside the table before a row starts and after it ends:

* `done`: it ran. The same command run again skips it.
* `failed`: nothing can have been entered. The same command run again tries it again.
* `unsure`: it broke off after a click or a key, or nightskill was stopped in the middle. Only a person can see whether it
  is in the app, so it runs again only with --retry-unsure.
"""

from __future__ import annotations

import contextlib
import csv
import hashlib
import io
import json
import locale
import os
import queue
import re
import subprocess
import sys
import threading
import time
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import date, datetime
from datetime import time as time_of_day
from pathlib import Path
from typing import Any

from nightskill.assistant import BadArguments, Tool, arguments
from nightskill.drivers.words import fold

ROW_S = 240.0  # seconds a row may take: a CAPTCHA in its way takes up to 150
STOP_AFTER = 5  # rows in a row that did not work: the app changed or is gone, and the rest would fail too

# Runs in the app's folder. The first line is {"app", "spec"}, then one line of arguments for each row.
WORKER = """
import json, os, sys
out = os.fdopen(os.dup(1), "w")
os.dup2(2, 1)
sys.path.insert(0, sys.argv[1])
import ns_runtime as rt
job = json.loads(sys.stdin.readline())
for line in sys.stdin:
    if hasattr(rt, "run_row"):
        said = rt.run_row(job["app"], job["spec"], json.loads(line))
    else:
        said = {"status": "stop", "detail": "this app's tools came with an older nightskill and cannot run a table"}
    out.write(json.dumps(said, default=str) + "\\n")
    out.flush()
"""


class TableError(ValueError):
    """The table or its columns do not fit; the text says what to do. `problem`: the word that the app has a sentence for."""

    def __init__(self, said: str, problem: str = "") -> None:
        super().__init__(said)
        self.problem = problem


# the table -------------------------------------------------------------------------------------------------------


def _cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat() if value.time() == datetime.min.time() else value.isoformat(sep=" ")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, time_of_day):
        return value.isoformat("seconds" if value.second else "minutes")
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _own() -> list[str]:
    """The encodings that Excel on this computer can have saved a CSV in. The Turkish one reads what is Western too."""
    own = locale.getencoding().lower()
    return [*([own] if re.fullmatch(r"cp\d+", own) else []), "cp1254", "cp1250", "latin-1"]


def _start(lines: list[list[str]]) -> int:
    """The row that names the columns: a title over the table is a cell for itself."""
    return next((n for n, row in enumerate(lines[:10]) if sum(map(bool, row)) > 1), 0)


def read_table(path: Path, encoding: str | None = None, guess: bool = False) -> tuple[list[str], list[dict[str, str]]]:
    """(columns, rows) of a CSV or .xlsx file: its first sheet, whose first row names the columns. `guess`: a person sees
    what was read before anything runs, so the encoding is found, a title over the table is passed and two columns of one name get a number."""
    if not path.is_file():
        raise TableError(f"there is no file {path}", "nofile")
    if path.suffix.lower() in (".xlsx", ".xlsm"):
        import openpyxl

        try:
            sheet = openpyxl.load_workbook(path, read_only=True, data_only=True).worksheets[0]
        except Exception as exc:  # noqa: BLE001 - not a workbook, a password
            raise TableError(f"{path.name} could not be read as an Excel file: {exc}", "unreadable") from None
        lines = [[_cell(c) for c in row] for row in sheet.iter_rows(values_only=True)]
    elif path.suffix.lower() == ".xls":
        raise TableError(f"{path.name} is in the old Excel format: save it as .xlsx or .csv", "oldexcel")
    else:
        raw = path.read_bytes()
        for enc in [encoding] if encoding else ["utf-8-sig", *(["utf-16"] if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else []), *(_own() if guess else [])]:
            try:
                text = raw.decode(enc)
                break
            except (UnicodeDecodeError, LookupError):
                continue
        else:
            raise TableError(f"{path.name} is not in {encoding or 'UTF-8'}: name its encoding, for example --encoding cp1254 "
                             "(Turkish Excel) or --encoding cp1252 (Western Excel)")
        first = "\n".join(text.lstrip().splitlines()[:5 if guess else 1])
        mark = max(",;\t|", key=first.count)
        try:
            lines = [[c.strip() for c in row] for row in csv.reader(io.StringIO(text, newline=""), delimiter=mark)]
        except csv.Error as exc:
            raise TableError(f"{path.name} could not be read as a table: {exc}", "notable") from None
    lines = [row for row in lines if any(row)]
    if not lines:
        raise TableError(f"{path.name} is empty", "emptytable")
    if guess:
        lines = lines[_start(lines):]
    columns = [c or f"column {i + 1}" for i, c in enumerate(lines[0])]
    if guess:
        columns = [c if (n := columns[:i].count(c)) == 0 else f"{c} ({n + 1})" for i, c in enumerate(columns)]
    if twice := [c for c, n in Counter(columns).items() if n > 1]:
        raise TableError(f"{path.name} has more than one column called {', '.join(twice)}")
    return columns, [dict(zip(columns, [*row, *[""] * (len(columns) - len(row))])) for row in lines[1:]]


def _key(name: str) -> str:
    return re.sub(r"[\W_]+", "", fold(name))


def match_columns(tool: Tool, columns: list[str], mapping: dict[str, str], fixed: dict[str, str]) -> dict[str, str]:
    """{argument: column}. By name, or as `mapping` {column: argument} says; the arguments in `fixed` need no column."""
    params = {p["name"]: p for p in tool.spec.get("params") or []}
    for column, param in mapping.items():
        if column not in columns:
            raise TableError(f"the table has no column {column}. Its columns: {', '.join(columns)}")
        if param not in params:
            raise TableError(f"{tool.name} has no argument {param}. It is {tool.line()}")
    if unknown := [n for n in fixed if n not in params]:
        raise TableError(f"{tool.name} has no argument {', '.join(unknown)}. It is {tool.line()}")
    out = {param: column for column, param in mapping.items()}
    for name in params:
        if name not in out and name not in fixed:
            same = [c for c in columns if _key(c) == _key(name) and c not in mapping]
            if len(same) == 1:
                out[name] = same[0]
    if missing := [n for n, p in params.items() if n not in out and n not in fixed and not p.get("optional")]:
        free = [c for c in columns if c not in out.values()]
        raise TableError(f"no column for {', '.join(missing)}. Say which one it is with --map \"COLUMN={missing[0]}\", or give one "
                         f"value for all rows with {missing[0]}=VALUE. Columns without a use: {', '.join(free) or 'none'}")
    if params and not out:
        raise TableError(f"no column of the table is an argument of {tool.name}. It is {tool.line()}")
    return out


def _number(text: str, comma: bool) -> str:
    text = re.sub(r"[\s\u00a0]", "", text)
    return text.replace(".", "").replace(",", ".") if comma else re.sub(r",(?=\d{3}(\D|$))", "", text)


@dataclass
class Row:
    line: int  # as the table counts its rows, without the header
    params: dict[str, Any]
    problem: str = ""
    key: str = ""


def prepare(tool: Tool, rows: list[dict[str, str]], used: dict[str, str], fixed: dict[str, str]) -> list[Row]:
    """The call each row makes. A value the tool does not take is the row's `problem`, and nothing is run for it."""
    params = {p["name"]: p for p in tool.spec.get("params") or []}
    numbers = {n: c for n, c in used.items() if params[n].get("type") in ("number", "integer")}
    # "1.234,50": a column with one such value writes all its numbers with a comma.
    comma = {n: any(re.search(r",\d{1,2}$", r[c]) for r in rows) for n, c in numbers.items()}
    out, seen = [], Counter()
    for i, r in enumerate(rows, 1):
        given = {**fixed, **{n: _number(r[c], comma[n]) if n in numbers else r[c] for n, c in used.items() if r[c] != ""}}
        row = Row(i, dict(given))
        if empty := [n for n, p in params.items() if n not in given and not p.get("optional")]:
            row.problem = f"{', '.join(used.get(n, n) for n in empty)} is empty"
        else:
            try:
                row.params = arguments(tool, given)
            except BadArguments as exc:
                row.problem = str(exc)
        # Two rows alike are two entries: the second one has a key of its own. The row's place is not in it, so a row
        # that is added above does not make the ones below run again.
        same = json.dumps([tool.name, row.params], sort_keys=True, ensure_ascii=False, default=str)
        seen[same] += 1
        row.key = hashlib.sha256(f"{same}#{seen[same]}".encode()).hexdigest()[:20]
        out.append(row)
    return out


# the journal -----------------------------------------------------------------------------------------------------


class Busy(RuntimeError):
    """Another nightskill runs this table with this tool now."""


class Journal:
    """What became of each row, one line for its start and one for its end, on the disk before the next thing happens."""

    def __init__(self, table: Path, tool: str) -> None:
        self.path = table.with_name(f"{table.stem}.{tool}.journal.jsonl")
        self.lock = self.path.with_suffix(".lock")
        self.last: dict[str, dict[str, Any]] = {}
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                try:
                    entry = json.loads(line)
                    self.last[entry["key"]] = entry
                except (ValueError, KeyError, TypeError):
                    continue  # the line that was written when the computer went off
        for entry in self.last.values():
            if entry.get("status") == "started":
                entry.update(status="unsure", detail="nightskill was stopped while this row ran")

    def __enter__(self) -> Journal:
        from nightskill.runtime.ns_runtime import _alive

        try:
            fd = os.open(self.lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                pid = int(self.lock.read_text() or 0)
            except (OSError, ValueError):
                pid = 0
            if os.name == "nt" or (pid and _alive(pid)):
                raise Busy(f"this table runs with this tool already (process {pid}). If it does not, delete {self.lock}") from None
            self.lock.unlink(missing_ok=True)
            return self.__enter__()
        with os.fdopen(fd, "w") as f:
            f.write(str(os.getpid()))
        fresh = not self.path.exists() or self.path.read_bytes()[-1:] in (b"", b"\n")
        self.file = self.path.open("a", encoding="utf-8")
        if not fresh:
            self.file.write("\n")  # after a line that was cut off
        return self

    def __exit__(self, *_: object) -> None:
        self.file.close()
        self.lock.unlink(missing_ok=True)

    def status(self, row: Row) -> str:
        return str(self.last.get(row.key, {}).get("status") or "")

    def note(self, row: Row, status: str, detail: str = "", result: str = "") -> None:
        entry = {"key": row.key, "row": row.line, "status": status, "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                 **({"detail": detail[:1000]} if detail else {}), **({"result": result[:20000]} if result else {})}
        self.last[row.key] = entry
        self.file.write(json.dumps(entry, ensure_ascii=False) + "\n")
        self.file.flush()
        os.fsync(self.file.fileno())


# the run ---------------------------------------------------------------------------------------------------------


class Worker:
    """The process that holds the app's runtime. Ctrl-C does not reach it, so the row it is at can end."""

    code = WORKER

    def __init__(self, tool: Tool) -> None:
        own = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        self.proc = subprocess.Popen([sys.executable, "-c", self.code, str(tool.folder)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                                     env={**os.environ, "NIGHTSKILL_EXPLAIN": "0", "NIGHTSKILL_KEEP_CALLS": "0"}, **own)
        self.said: queue.Queue[str] = queue.Queue()
        threading.Thread(target=self._listen, daemon=True).start()
        self._tell({"app": tool.app, "spec": tool.spec})

    def _listen(self) -> None:
        for line in self.proc.stdout:
            self.said.put(line)
        self.said.put("")

    def _tell(self, what: Any) -> None:
        try:
            self.proc.stdin.write(json.dumps(what) + "\n")
            self.proc.stdin.flush()
        except OSError:
            pass  # it is gone: run() hears it

    def run(self, params: dict[str, Any], timeout: float = ROW_S) -> dict[str, str]:
        self._tell(params)
        try:
            line = self.said.get(timeout=timeout)
        except queue.Empty:
            self.close()
            return {"status": "unsure", "detail": f"it took longer than {timeout:.0f} seconds and was stopped"}
        try:
            return json.loads(line)
        except ValueError:
            with contextlib.suppress(subprocess.TimeoutExpired):  # its output closes a moment before it is gone
                self.proc.wait(timeout=5)
            return {"status": "unsure", "detail": f"the tool's process ended (exit code {self.proc.poll()})"}

    @property
    def alive(self) -> bool:
        return self.proc.poll() is None

    def close(self) -> None:
        try:
            self.proc.stdin.close()
            self.proc.wait(5)
        except (OSError, subprocess.TimeoutExpired):
            self.proc.kill()
            self.proc.wait()


@dataclass
class Report:
    ran: int = 0
    now: Counter = field(default_factory=Counter)  # what the rows of this run became
    stopped: str = ""


def todo(rows: list[Row], journal: Journal, retry_unsure: bool = False, limit: int = 0) -> list[Row]:
    """The rows that still have to run."""
    skip = {"done"} if retry_unsure else {"done", "unsure"}
    left = [r for r in rows if not r.problem and journal.status(r) not in skip]
    return left[:limit] if limit else left


def run_rows(tool: Tool, rows: list[Row], journal: Journal, tell: Callable[[Row, dict[str, str]], None],
             stop: threading.Event | None = None, pause: float = 0.0, worker: Callable[[Tool], Any] = Worker) -> Report:
    """Runs `rows` one after the other. `stop` ends it after the row that runs."""
    report, bad, w = Report(), 0, None
    try:
        for row in rows:
            if stop is not None and stop.is_set():
                report.stopped = "stopped by you"
                break
            if w is None or not w.alive:
                w = worker(tool)
            journal.note(row, "started")
            said = w.run(row.params)
            if said["status"] == "stop":  # nothing was done for this row, and the next ones would end the same way
                journal.note(row, "failed", said.get("detail", ""))
                report.stopped = said.get("detail", "")
                break
            journal.note(row, said["status"], said.get("detail", ""), said.get("result", ""))
            report.ran += 1
            report.now[said["status"]] += 1
            tell(row, said)
            bad = 0 if said["status"] == "done" else bad + 1
            if bad >= STOP_AFTER:
                report.stopped = f"{STOP_AFTER} rows one after the other did not work. The last one: {said.get('detail', '')}"
                break
            if pause and row is not rows[-1]:
                (stop.wait if stop is not None else time.sleep)(pause)
    finally:
        if w is not None:
            w.close()
    return report


# the result ------------------------------------------------------------------------------------------------------


def _safe(text: str) -> str:
    """A text of the app as a cell that a spreadsheet does not run as a formula."""
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") and not re.fullmatch(r"[+-]?[\d.,]+", text) else text


def outcome(rows: list[Row], journal: Journal) -> Iterator[tuple[Row, str, str, str]]:
    """(row, status, detail, result) of every row, those of earlier runs too."""
    for row in rows:
        e = journal.last.get(row.key, {})
        if row.problem:
            yield row, "not run", row.problem, ""
        else:
            yield row, str(e.get("status") or "not run"), str(e.get("detail") or ""), str(e.get("result") or "")


def write_result(path: Path, columns: list[str], table: list[dict[str, str]], rows: list[Row], journal: Journal,
                 with_result: bool) -> None:
    """The table with what became of each row, as a new file."""
    more = ["nightskill_status", "nightskill_detail", *(["nightskill_result"] if with_result else [])]
    part = path.with_suffix(".part")
    with part.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow([*columns, *more])
        for source, (_, status, detail, result) in zip(table, outcome(rows, journal)):
            w.writerow([*(source[c] for c in columns), status, _safe(detail), *([_safe(result)] if with_result else [])])
    part.replace(path)
