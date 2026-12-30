"""A job as a link: `nightskill job share NAME` gives it, `nightskill run LINK` runs it on another computer.

The job is in the link itself, after the `#`, so nothing is uploaded and there is no account. A browser does not send that part
to the site either: docs/assets/share.js reads it on the page and shows what the job does.

Whoever wrote the link is a stranger to the one who opens it. So a job from a link is read as data and checked here, shown before its
first run, and marked with `shared`. As long as it has that mark (web_job.py, watch.py, ask.py):
- it runs in a window without your saved sessions, so you are signed in nowhere
- a login is only typed at the site it is saved for, and a password only into a password field
- no agent and no model gets it as a tool, since its description is a stranger's text
"""

from __future__ import annotations

import base64
import ipaddress
import json
import re
import zlib
from dataclasses import replace
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from nightskill import web_job as W
from nightskill.js_steps import NotUnderstood, parse

PAGE = "https://nightskill.web.app/docs/share/"
VERSION = "1"
MAX_BYTES = 200_000  # of a job, unpacked
MAX_STEPS, MAX_INPUTS, MAX_TEXT = 200, 40, 20_000
PAYLOAD = re.compile(r"#(\d+)\.([A-Za-z0-9_-]+)$")
TYPES = ("fill", "pressSequentially")
READS = {"step": int, "pattern": str, "many": bool, "limit": (str, int), "after": str, "until": str, "else": list}
# What a control character or a change of the writing direction could hide in a terminal.
HIDDEN = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]")
SECRET = re.compile(r"\b(?:sk-|gh[pousr]_|github_pat_|xox[abprs]-|AKIA|eyJ)[\w-]{12,}|"
                    r"[?&;](?:\w*token|(?:api[_-]?)?key|secret|sig|signature|session\w*|auth|password|pwd)=(?!<<)[^&'\"\s]{8,}", re.I)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+\w")


class ShareError(ValueError):
    """The job cannot be shared, or what came is not a job that may run here. The text says why."""


# Sending


def ready(job: W.WebJob, examples: bool | None = None) -> tuple[W.WebJob, list[str]]:
    """The job as it goes out, and what its owner should know. The values of the first time stay out of a job that sends or saves
    something, since they are often about a person. `examples` decides it otherwise."""
    notes = []
    keep = not changes(job) if examples is None else examples
    out = _without_choices(replace(job, was={}, tried=False, shared="", by="", reopen={}))
    if not keep:
        out = _without_examples(out)
        if job.inputs:
            notes.append("the values you used are not in it" + ("" if examples is False else ". --examples puts them in"))
    if SECRET.search(json.dumps(out.as_dict(), ensure_ascii=False)):
        raise ShareError("something in it looks like a key or a token, so no link was made")
    if mails := sorted(set(EMAIL.findall(json.dumps(out.as_dict(), ensure_ascii=False)))):
        notes.append(f"it has {', '.join(mails)} in it")
    if near := [h for h in hosts(out) if private(h)]:
        notes.append(f"{', '.join(near)} is only there on your computer or in your network")
    if any("<<login." in s for s in job.steps):
        notes.append(f"your login of {job.site} is not in it: others use their own")
    else:
        from nightskill.sessions import lookup

        if lookup(job.site):
            notes.append(f"your saved session of {job.site} is not in it, so it works for others only when the pages need no login")
    return check(out.as_dict()), notes


def _without_choices(job: W.WebJob) -> W.WebJob:
    """What a site offers in its lists can be the names of people there."""
    return replace(job, choices={}, inputs={n: {k: x for k, x in v.items() if k != "options"} for n, v in job.inputs.items()})


def _without_examples(job: W.WebJob) -> W.WebJob:
    values = {str(e) for v in job.inputs.values() for e in (v.get("example") if isinstance(v.get("example"), list) else [v.get("example")]) if e}

    def clean(text: str) -> str:
        for value in sorted(values, key=len, reverse=True):
            v = re.escape(value)
            text = re.sub(rf"\s*[,;(]?\s*(?:as in|such as|e\.g\.|i\.e\.|for example|for instance|like)[,:]?\s+[\"'`]?{v}[\"'`]?\)?", "", text, flags=re.I)
            text = re.sub(rf"(?<!\w){v}(?!\w)", "...", text) if len(value) > 2 else text
        return text.strip()
    inputs = {n: {k: clean(x) if k == "description" else x for k, x in v.items() if k != "example"} for n, v in job.inputs.items()}
    return replace(job, description=clean(job.description), inputs=inputs)


def link(job: W.WebJob) -> str:
    data = {k: v for k, v in job.as_dict().items() if k != "kind" and v is not False}
    packer = zlib.compressobj(9, zlib.DEFLATED, -15)
    packed = packer.compress(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()) + packer.flush()
    return f"{PAGE}#{VERSION}.{base64.urlsafe_b64encode(packed).decode().rstrip('=')}"


# Receiving


def is_source(text: str) -> bool:
    """Whether that is a link or a file with a job, and not the name of one."""
    return not re.search(r"\s", text) and (text.startswith(("https://", "http://")) or text.endswith((".yaml", ".yml")))


def get(source: str) -> W.WebJob:
    """The checked job of a link, of a page that has it as a file (a gist, a file on GitHub), or of a file here."""
    if m := PAYLOAD.search(source):
        if m.group(1) != VERSION:
            raise ShareError("this link was made by a newer nightskill: pip install -U nightskill")
        data = _unpacked(m.group(2))
    elif source.startswith(("https://", "http://")):
        data = _read(_download(source))
    else:
        try:
            with Path(source).expanduser().open("rb") as f:
                data = _read(f.read(MAX_BYTES + 1))
        except OSError as exc:
            raise ShareError(f"{source} cannot be read: {exc.strerror}") from None
    return replace(check(data), reopen={}, choices={}, shared="a link" if source.startswith("http") else "a file")


def _unpacked(text: str) -> Any:
    try:
        unpacker = zlib.decompressobj(-15)
        raw = unpacker.decompress(base64.urlsafe_b64decode(text + "=" * (-len(text) % 4)), MAX_BYTES)
        if unpacker.unconsumed_tail:
            raise ShareError("the job in this link is too large")
        if not unpacker.eof:
            raise ValueError("cut off")
        return json.loads(raw)
    except ShareError:
        raise
    except (ValueError, zlib.error, RecursionError):
        raise ShareError("this link is not whole: copy all of it, also what comes after the #") from None


def _download(url: str) -> bytes:
    import httpx

    parts = urlparse(url)
    if parts.scheme != "https":
        raise ShareError("a job is only loaded over https")
    if parts.hostname == "gist.github.com" and not parts.path.rstrip("/").endswith("/raw"):
        url = f"https://gist.github.com{parts.path.rstrip('/')}/raw"
    elif parts.hostname == "github.com":
        url = f"https://github.com{parts.path.replace('/blob/', '/raw/', 1)}"
    out = b""
    try:
        with httpx.stream("GET", url, follow_redirects=True, timeout=20) as r:
            r.raise_for_status()
            if r.url.scheme != "https":
                raise ShareError("a job is only loaded over https")
            for part in r.iter_bytes():
                out += part
                if len(out) > MAX_BYTES:
                    break
    except httpx.HTTPStatusError as exc:
        raise ShareError(f"{parts.hostname} answers {exc.response.status_code}") from None
    except httpx.HTTPError as exc:
        raise ShareError(f"{parts.hostname} cannot be reached ({type(exc).__name__})") from None
    return out


def _read(raw: bytes) -> Any:
    import yaml

    class Plain(yaml.SafeLoader):
        """Without aliases: a few lines of them can become gigabytes."""

        def compose_node(self, parent: Any, index: Any) -> Any:
            if self.check_event(yaml.events.AliasEvent):
                raise yaml.YAMLError("an alias")
            return super().compose_node(parent, index)

    if len(raw) > MAX_BYTES:
        raise ShareError("it is too large for a job")
    try:
        return yaml.load(raw.decode(), Loader=Plain)  # noqa: S506 - a SafeLoader
    except (ValueError, yaml.YAMLError, RecursionError):
        raise ShareError("there is no job there") from None


def _need(ok: Any, why: str) -> None:
    if not ok:
        raise ShareError(f"it is not a job that can run here: {why}")


def _number(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def check(data: Any) -> W.WebJob:
    """The job, when all of it is what a job may be."""
    _need(isinstance(data, dict) and isinstance(data.get("steps"), list), "it has no steps")
    _need(data.get("kind", "web") == "web", "only jobs in websites can be shared")
    _texts(data)
    job = W.from_dict(data) if {"name", "description", "site"} <= data.keys() else None
    _need(job and all(isinstance(getattr(job, k), str) for k in ("name", "description", "site", "answer", "line", "title", "by")), "name, description or site is missing")
    _need(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", job.name), "its name")
    _need(re.fullmatch(r"[\w.-]+(:\d+)?", job.site), "its site")
    _need(0 < len(job.steps) <= MAX_STEPS and all(isinstance(s, str) for s in job.steps), "its steps")
    _need(all(isinstance(getattr(job, k), bool) for k in ("acts", "slow", "closes")), "acts, slow or closes")
    _inputs(job)
    # In one line each: a text with several could look like more lines of what is shown before the first run.
    job = replace(job, description=" ".join(job.description.split()), title=" ".join(job.title.split())[:120], inputs={
        n: {**v, **({"description": " ".join(v["description"].split())} if "description" in v else {})} for n, v in job.inputs.items()})
    for n, line in enumerate(job.steps, 1):
        _step(job, line, f"step {n}")
    _need(parse(job.steps[0])[0][0] == "goto", "its first step opens no page")
    _reads(job)
    _need(isinstance(job.repeat, list) and all(
        isinstance(r, dict) and r.keys() == {"input", "first", "last"} and isinstance(r["input"], str) and job.inputs.get(r["input"], {}).get("list")
        and _number(r["first"]) and _number(r["last"]) and 0 <= r["first"] <= r["last"] < len(job.steps) for r in job.repeat), "its lists")
    _need(isinstance(job.fixes, list), "its fixes")
    for fix in job.fixes:
        _need(isinstance(fix, dict) and fix.keys() in ({"first"}, {"step", "instead"}) and isinstance(fix.get("first", []), list), "its fixes")
        for line in [*fix.get("first", []), *(fix[k] for k in ("step", "instead") if k in fix)]:
            _need(isinstance(line, str) and "<<login." not in line, "its fixes")
            _step(job, line, "a fix")
            _need("first" not in fix or not (W.acts(line) or parse(line)[-1][0] != "click"), "a fix does more than to close a window")
    if any("<<login." in s for s in job.steps):
        _need(not any(parse(s)[-1][0] == "evaluate" for s in job.steps), "it signs in and also runs code of its own in the page")
    return replace(job, acts=changes(job), was={}, tried=False, shared="")


def _texts(value: Any, depth: int = 0) -> None:
    """No text of it is endless or has signs that hide something."""
    _need(depth < 8, "it is too deep")
    if isinstance(value, str):
        _need(len(value) <= MAX_TEXT and not HIDDEN.search(value), "a text in it is too long or has hidden signs")
    elif isinstance(value, dict):
        for k, v in value.items():
            _need(isinstance(k, str), "a name in it")
            _texts(k, depth + 1)
            _texts(v, depth + 1)
    elif isinstance(value, list):
        for v in value:
            _texts(v, depth + 1)
    else:
        _need(value is None or isinstance(value, (bool, int, float)), "a value in it")


def _inputs(job: W.WebJob) -> None:
    _need(isinstance(job.inputs, dict) and len(job.inputs) <= MAX_INPUTS, "its inputs")
    for name, v in job.inputs.items():
        _need(re.fullmatch(r"[A-Za-z]\w{0,63}", name) and isinstance(v, dict) and v.keys() <= {"description", "example", "list", "label"}, "its inputs")
        _need(isinstance(v.get("description", ""), str) and isinstance(v.get("label", ""), str) and isinstance(v.get("list", False), bool), f"its input {name}")
        example = v.get("example", "")
        _need(all(isinstance(e, str) for e in example) if v.get("list") and isinstance(example, list) else isinstance(example, str), f"its input {name}")


def _holes(job: W.WebJob, text: str, where: str, more: set[str] = frozenset()) -> None:
    for name, change in W.HOLE.findall(text):
        _need(name in job.inputs or name in more, f"{where} needs {name}, which is no input")
        _need(not change or change in W.FILTERS, f"{where} has the unknown filter {change}")


def _step(job: W.WebJob, line: str, where: str) -> None:
    _need(W.understood(line), f"{where} is not one that can be read")
    try:
        calls = parse(line)
    except (NotUnderstood, RecursionError):  # pragma: no cover - understood() has just read it
        _need(False, where)
    _holes(job, line, where, {"login.user", "login.password"})
    if calls[0][0] == "evaluate":
        _need(calls[0][1] and isinstance(calls[0][1][0], str), where)
    if calls[0][0] == "goto":
        _need(len(calls[0][1]) >= 1 and isinstance(calls[0][1][0], str), where)
        to = urlparse(calls[0][1][0])
        _need(to.scheme in ("http", "https") and to.hostname and "@" not in to.netloc and "<<" not in to.netloc, f"{where} opens {calls[0][1][0][:80]}")
    if "<<login." in line:  # the login goes into a field and nowhere else
        _need(calls[-1][0] in TYPES and calls[-1][1] and calls[-1][1][0] in ("<<login.user>>", "<<login.password>>")
              and "<<login." not in json.dumps([calls[:-1], calls[-1][1][1:]], default=str), f"{where} does something else with a login than to type it")


def _reads(job: W.WebJob) -> None:
    _need(isinstance(job.reads, list) and len(job.reads) <= MAX_STEPS, "what it reads")
    found = set()
    for r in job.reads:
        _need(isinstance(r, dict) and {"step", "pattern"} <= r.keys() <= READS.keys(), "what it reads")
        _need(all(isinstance(v, READS[k]) for k, v in r.items()), "what it reads")
        _need(_number(r["step"]) and 0 <= r["step"] < len(job.steps), "what it reads")
        for k in ("pattern", "limit", "after", "until"):
            _holes(job, str(r.get(k, "")), "what it reads")
        _need(len(r.get("else", [])) <= 50 and all(isinstance(p, str) for p in r.get("else", [])), "what it reads")
        for p in r.get("else", []):
            _holes(job, p, "what it reads")
        try:
            first, *others = [set(re.compile(W.HOLE.sub("x", p), re.M).groupindex) for p in (r["pattern"], *r.get("else", []))]
            _need(all(o == first for o in others), "what it reads")
            found |= first
        except (re.error, RecursionError, OverflowError):
            _need(False, "a pattern of it")
    for text in (job.answer, job.line):
        _holes(job, text, "its answer", found | {"n"})


# What a person sees before it runs


def hosts(job: W.WebJob) -> list[str]:
    return list(dict.fromkeys(urlparse(parse(s)[0][1][0]).netloc for s in job.steps if parse(s)[0][0] == "goto"))


def changes(job: W.WebJob) -> bool:
    """Whether it sends or saves something. What its own steps say counts, whatever the job says about itself."""
    from nightskill.step_help import sends

    return bool(job.acts or any(W.acts(s) or sends(job, n) for n, s in enumerate(job.steps)))


def private(host: str) -> bool:
    """Whether an address is one of your computer or your own network."""
    name = urlparse(f"//{host}").hostname or ""
    try:
        return not ipaddress.ip_address(name).is_global
    except ValueError:
        return "." not in name or name.endswith((".local", ".internal", ".lan", ".home", ".corp", ".localhost", ".test"))


def about(job: W.WebJob) -> list[tuple[str, str]]:
    """(what, said) of a job from a link. Only the first is the sender's word, the others are read from its steps."""
    near = [h for h in hosts(job) if private(h)]
    acting = [str(n + 1) for n in W.sending(job)]
    script = any(parse(s)[-1][0] == "evaluate" for s in job.steps)
    out = [("it says", job.description),
           ("opens", ", ".join(hosts(job)) + (f" ({', '.join(near)}: on your computer or in your network)" if near else "")),
           ("changes", (f"yes, it sends or saves something on the site{f' (step {acting[-1]})' if acting else ''}") if job.acts else
            "no step says that it sends or saves something"),
           ("login", f"types your own login of {job.site}, there and nowhere else" if any("<<login." in s for s in job.steps) else
            "none. It runs in a window of its own, where you are signed in nowhere")]
    if script:
        out.append(("script", "it runs one of its own in the page: the steps show it"))
    for n, v in job.inputs.items():
        example = v.get("example", "")
        shown = ", ".join(example) if isinstance(example, list) else example
        out.append(("input", n + (f"={shown}" if shown else "") + (f"  {v['description']}" if v.get("description") else "")))
    return out


def steps(job: W.WebJob) -> list[str]:
    """Its steps, one line each."""
    out = [" ".join(re.sub(r"^await page[.]", "", s).rstrip(";").split()) for s in job.steps]
    for r in job.repeat:
        for n in range(r["first"], r["last"] + 1):
            out[n] += f"   (for each of {r['input']})"
    return out + [f"when something is in the way: {' '.join(s.split())}" for f in job.fixes for s in f.get("first", [])]


def same(a: W.WebJob, b: W.WebJob) -> bool:
    """Whether they do the same: what helped a run here, and where it came from, does not count."""
    a, b = (_without_choices(replace(x, fixes=[], shared="", tried=False, was={}, by="", reopen={})) for x in (a, b))
    return a == b


def keep(job: W.WebJob) -> W.WebJob:
    """Saves it under its own name, or the next one when another job has that."""
    from nightskill import jobs as J

    name, n = job.name, 2
    while name in J.names():
        name, n = f"{job.name[:60]}-{n}", n + 1
    job = replace(job, name=name)
    W.save(job)
    return job
