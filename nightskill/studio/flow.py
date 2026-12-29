"""A job as cards that a person can read and change, and back.

The steps of a web job are lines of code. Here they become facts: what is done, to which control, with which value. The app puts them in
words, in the person's language. What the person changes is a small list of changes, and each one is made in the job itself."""

from __future__ import annotations

import contextlib
import json
import re
import unicodedata
from collections.abc import Callable
from dataclasses import replace
from typing import Any
from urllib.parse import quote, urlparse

from nightskill import web_job as W
from nightskill.js_steps import Regex, parse
from nightskill.studio import reading as R

ONE_HOLE = re.compile(r"^<<\s*([\w.]+)\s*>>$")


class FlowError(ValueError):
    """The change cannot be made; the text says why."""


def slug(text: str) -> str:
    """A title as a name for the file and for commands."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", text.lower().replace("\u0131", "i")) if not unicodedata.combining(c))
    out = re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:48].strip("-")
    return out or "flow"


def free_name(title: str) -> str:
    from nightskill.jobs import names

    base, taken = slug(title), set(names())
    return next(n for n in (base, *(f"{base}-{k}" for k in range(2, 10000))) if n not in taken)


def free_title(title: str, name: str = "") -> str:
    """Two flows with the same title cannot be told apart. `name`: the flow that is to have it."""
    taken = set()
    for other in W.names():
        with contextlib.suppress(Exception):
            taken |= {W.load(other).title.casefold()} if other != name else set()
    return next(t for t in (title, *(f"{title} {k}" for k in range(2, 10000))) if t.casefold() not in taken)


def input_name(label: str, taken: Any = ()) -> str:
    out = re.sub(r"^\d+_?", "", slug(label).replace("-", "_"))[:30].strip("_") if label.strip() else ""
    out = out or "text"
    return next(n for n in (out, *(f"{out}_{k}" for k in range(2, 1000))) if n not in taken and n != "login")


def control(calls: list[Any]) -> dict[str, str]:
    """The control of a step: its role and what a person calls it."""
    role = label = ""
    for name, args in calls[:-1]:
        options = args[-1] if args and isinstance(args[-1], dict) else {}
        first = args[0] if args and not isinstance(args[0], dict) else ""
        if name == "getByRole":
            role, label = str(first), _text(options.get("name", "")) or label
        elif name in ("getByText", "getByLabel", "getByPlaceholder", "getByTitle", "getByAltText"):
            label = _text(first)
        elif name == "getByTestId":
            label = label or spoken(_text(first))
        elif name == "locator" and not label:
            css = str(first)
            m = re.search(r'''=\s*["']?([^"'\]]+)["']?\]\s*$''', css) or re.search(r"#([\w-]+)\s*$", css)
            label = spoken(m.group(1)) if m else ""
        if options.get("hasText"):
            label = _text(options["hasText"])
    return {"role": role, "label": label.strip().rstrip(":*").strip()}


def _text(value: Any) -> str:
    return re.sub(r"\\(.)", r"\1", value.pattern).strip("^$") if isinstance(value, Regex) else str(value or "")


def spoken(attribute: str) -> str:
    return re.sub(r"(?<=[a-z])(?=[A-Z])|[-_.]+", " ", attribute).strip().capitalize()


def fact(job: W.WebJob, n: int) -> dict[str, Any]:
    """What one step does, without words."""
    from nightskill.step_help import sends

    calls = parse(job.steps[n])
    does, args = calls[-1]
    value = str(args[0]) if args and not isinstance(args[0], (dict, Regex)) else ""
    out: dict[str, Any] = {"step": n, **control(calls)}
    if len(calls) == 1:
        if does == "goto":
            to = urlparse(value)
            return out | {"kind": "open", "value": value, "host": to.netloc, "path": to.path if to.path != "/" else ""}
        return out | {"kind": {"evaluate": "script", "goBack": "back"}.get(does, "reload")}
    if does in ("fill", "pressSequentially"):
        m = ONE_HOLE.match(value)
        name = m.group(1) if m else ""
        nearest = str(job.inputs.get(name, {}).get("label") or "")  # of a field with two labels
        return out | {"kind": "type", "value": value, "input": name} | ({"label": nearest} if nearest and out["label"].endswith(" " + nearest) else {})
    if does == "selectOption":
        value = str(args[0].get("label") or args[0].get("value") or "") if args and isinstance(args[0], dict) else value
        m = ONE_HOLE.match(value)
        return out | {"kind": "choose", "value": value, "input": m.group(1) if m else ""}
    if does == "check" and out["role"] == "radio" and calls[-2][0] == "getByRole":  # the name of the control is what is chosen
        value, group = out["label"], control(calls[:-2] + [calls[-1]])
        name = m.group(1) if (m := ONE_HOLE.match(value)) else ""
        known = next((k for k, v in job.choices.items() if (job.inputs[name].get("example") if name in job.inputs else value) in v), "")
        return out | {"kind": "choose", "how": "radio", "label": group["label"] or known or (str(job.inputs.get(name, {}).get("label") or "") if name else value), "value": value, "input": name}
    if does == "setChecked" and value:
        m = ONE_HOLE.match(value)
        return out | {"kind": "tick", "value": value, "input": m.group(1) if m else "", "on": not m and W.ticked(value)}
    if does in ("check", "uncheck", "setChecked"):
        return out | {"kind": "tick", "on": does == "check" or bool(args and args[0] is True)}
    if does == "press":
        return out | {"kind": "press", "value": value}
    if does == "clear":
        return out | {"kind": "type", "value": "", "input": ""}
    if out["label"] and (m := re.fullmatch(r"<<\s*(\w+)\s*\|\s*each\s*>>", out["label"])):  # keys of the page that spell an input
        return out | {"kind": "type", "how": "keys", "label": str(job.inputs.get(m.group(1), {}).get("label") or m.group(1)), "value": f"<<{m.group(1)}>>", "input": m.group(1)}
    if does == "click" and args and isinstance(args[-1], dict) and args[-1].get("until"):
        value = str(args[-1]["until"])
        name = m.group(1) if (m := ONE_HOLE.match(value)) else ""
        return out | {"kind": "type", "how": "until", "label": str(job.inputs.get(name, {}).get("label") or out["label"]), "value": value, "input": name}
    return out | {"kind": "hover" if does == "hover" else "click", "sends": W.acts(job.steps[n]) or sends(job, n)}


EXAMPLE = re.compile(r"@|\d{2}|\.\.\.|\u2026")  # what stands in an empty field as an example is not its name


def cards(job: W.WebJob) -> list[dict[str, Any]]:
    """The steps in groups as a person would tell them: all fields of a form are one card."""
    out: list[dict[str, Any]] = []
    loops = {k: r["input"] for r in job.repeat for k in range(r["first"], r["last"] + 1)}
    for n in range(len(job.steps)):
        f = fact(job, n)
        if EXAMPLE.search(f.get("label") or "") and (called := job.inputs.get(f.get("input", ""), {}).get("label")):
            f["label"] = called
        login = f.get("input", "").startswith("login.")
        kind = "login" if login else "fill" if f["kind"] in ("type", "choose", "tick") else f["kind"]
        loop, last = loops.get(n, ""), out[-1] if out else None
        if last and last["kind"] == kind and kind in ("fill", "login") and last["loop"] == loop:
            last["items"].append(f)
        elif last and last["kind"] == "login" and kind in ("click", "press") and last["loop"] == loop and len(last["items"]) > 1 and "enter" not in last:
            last["items"].append(f)
            last["enter"] = True
        else:
            out.append({"kind": kind, "loop": loop, "items": [f]})
        for r in job.reads:
            if r["step"] == n:
                out.append({"kind": "read" if re.search(r"\(\?P<", r["pattern"]) else "check", "loop": loop,
                            "items": [{"step": n, "kind": "read", "read": job.reads.index(r), "many": bool(r.get("many")),
                                       "names": list(re.compile(W.HOLE.sub("x", r["pattern"])).groupindex), "value": _readable(r["pattern"])}]})
    for k, card in enumerate(out):
        card["id"] = f"c{k}"
        card["steps"] = [i["step"] for i in card["items"]] if card["kind"] not in ("read", "check") else []
        card["sends"] = any(i.get("sends") for i in card["items"])
        card.pop("enter", None)
    return out


def _readable(pattern: str) -> str:
    """A pattern as the text it looks for."""
    text = re.sub(r"\(\?P<(\w+)>(?:[^()\\]|\\.|\[[^\]]*\])*\)", r"[\1]", pattern)
    text = re.sub(r"\\d\+", "0", text)
    text = re.sub(r"\\(.)", r"\1", text)
    return " ".join(re.sub(r"\(\?:\.\*\\?n?\s*\)(?:\{\d+\})?|\^|\$", " ", text).split())


def boxes(job: W.WebJob) -> set[str]:
    """The inputs that say whether a box is ticked."""
    return {f["input"] for n in range(len(job.steps)) if (f := fact(job, n))["kind"] == "tick" and f.get("input")}


def shown(job: W.WebJob) -> dict[str, Any]:
    """All the app needs to draw a flow. No password is ever in a job, and neither is one here."""
    from nightskill import share

    login = any("<<login." in s for s in job.steps)
    ticks = boxes(job)
    drawn = cards(job)
    for item in (i for c in drawn for i in c["items"] if i["kind"] == "choose" and job.choices.get(i.get("label", ""))):
        item["options"] = job.choices[item["label"]]
    return {"name": job.name, "title": job.title or job.description.split(". ")[0][:80] or job.name, "description": job.description,
            "site": job.site, "hosts": share.hosts(job), "by": job.by, "acts": share.changes(job), "shared": job.shared, "login": login,
            "inputs": [{"name": n, "label": v.get("label") or n.replace("_", " ").capitalize(), "description": v.get("description", ""),
                        "example": v.get("example", ""), "list": bool(v.get("list")), "options": ["yes", "no"] if n in ticks else v.get("options", [])} for n, v in job.inputs.items()],
            "reopens": not job.reopen.get("off"), "cards": drawn, "seconds": job.was.get("seconds", 0)}


def card_of(job: W.WebJob, given: dict[str, Any]) -> list[str]:
    """The card of each step as it runs."""
    where = {n: c["id"] for c in cards(job) for n in c["steps"]}
    return [where.get(n, "") for n in origin(job, given)]


def origin(job: W.WebJob, given: dict[str, Any]) -> list[int]:
    """For each step as it runs, which one of the job it is: a list input writes its steps out, once for each entry."""
    out: list[int] = []
    counts = {n: len(W.items(given.get(n, v.get("example", "")), n)) for n, v in job.inputs.items() if v.get("list")}
    groups, n = {r["first"]: r for r in job.repeat}, 0
    while n < len(job.steps):
        block = range(n, groups[n]["last"] + 1) if n in groups else range(n, n + 1)
        for _ in range(counts.get(groups[n]["input"], 1) if n in groups else 1):
            out += block
        n = block[-1] + 1
    return out


# What a person changes ------------------------------------------------------------------------------------------------


def _with_value(line: str, value: str) -> str:
    """The step with another text in its last call."""
    calls = parse(line)
    does = calls[-1][0]
    if does == "check":  # one of several: its name is what is chosen
        head, mark, rest = line.rpartition('getByRole("radio", { name: ')
        if not mark:
            raise FlowError("this step has no text that could change")
        _, end = json.JSONDecoder().raw_decode(rest)
        return f"{head}{mark}{json.dumps(value, ensure_ascii=False)}{rest[end:rest.index('}', end)]}}}).check();"
    if does == "click":  # until it says so
        head, mark, rest = line.rpartition("until: ")
        return f"{head}{mark}{json.dumps(value, ensure_ascii=False)}{rest[rest.rindex(', within: '):]}"
    at = line.rindex(f".{does}(")
    return f"{line[:at]}.{does}({json.dumps(value, ensure_ascii=False)});"


def _uses(job: W.WebJob, name: str) -> bool:
    texts = [*job.steps, job.answer, job.line, *(str(r.get(k) or "") for r in job.reads for k in ("pattern", "limit", "after", "until")), *(p for r in job.reads for p in r.get("else", []))]
    return any(m.group(1) == name for t in texts for m in W.HOLE.finditer(t)) or any(r["input"] == name for r in job.repeat)


def _tidy_inputs(job: W.WebJob) -> W.WebJob:
    return replace(job, inputs={n: v for n, v in job.inputs.items() if _uses(job, n)})


def change(job: W.WebJob, changes: list[dict[str, Any]]) -> W.WebJob:
    """The job with a person's changes. Each is {"do": ..., ...}: the names below."""
    steps = job.steps
    for c in changes:
        does = {"title": _title, "value": _value, "input": _make_input, "label": _label, "remove": _remove, "url": _url, "check": _check, "reopen": _reopen, "fine": _fine}.get(str(c.get("do")))
        if does is None:
            raise FlowError(f"unknown change {c.get('do')!r}")
        job = does(job, c)
    # With other steps the record may be somewhere else. What the person said about it stays.
    return job if job.steps == steps else replace(job, reopen={k: v for k, v in job.reopen.items() if k in ("off", "fine")})


def _step_of(job: W.WebJob, c: dict[str, Any]) -> int:
    n = c.get("step")
    if not isinstance(n, int) or not 0 <= n < len(job.steps):
        raise FlowError("there is no such step")
    return n


def _title(job: W.WebJob, c: dict[str, Any]) -> W.WebJob:
    title = " ".join(str(c.get("title") or "").split())[:120]
    if not title:
        raise FlowError("a flow needs a name")
    return replace(job, title=title, description=" ".join(str(c.get("description", job.description)).split())[:2000] or title)


def _value(job: W.WebJob, c: dict[str, Any]) -> W.WebJob:
    """The same text every time, for a field or a choice."""
    n, value = _step_of(job, c), str(c.get("value") or "")
    f = fact(job, n)
    if f["kind"] == "tick":
        line = job.steps[n][:job.steps[n].rindex(".")]
        return _settled(replace(job, steps=[*job.steps[:n], f"{line}.{'check' if W.ticked(value) else 'uncheck'}();", *job.steps[n + 1:]]), f.get("input", ""), value)
    if f["kind"] not in ("type", "choose") or f.get("input", "").startswith("login.") or f.get("how") == "keys":
        raise FlowError("this step has no text to change")
    if "<<" in value:
        raise FlowError("a text cannot have << in it")
    return _settled(replace(job, steps=[*job.steps[:n], _with_value(job.steps[n], value), *job.steps[n + 1:]]), f.get("input", ""), value)


def _settled(job: W.WebJob, name: str, value: str) -> W.WebJob:
    """An input that no field takes any more has one value: it is written wherever the job still has the name of it."""
    if not name or any(fact(job, n).get("input") == name for n in range(len(job.steps))):
        return _tidy_inputs(job)

    def put(text: str, change: Callable[[str], str]) -> str:
        return W.HOLE.sub(lambda m: change(W.FILTERS[m.group(2)](value) if m.group(2) else value) if m.group(1) == name else m.group(), text)

    def in_step(line: str) -> str:
        address = parse(line)[0][0] == "goto"
        return put(line, lambda v: json.dumps(quote(v, safe="%") if address else v, ensure_ascii=False)[1:-1])
    reads = [{**r, "pattern": put(r["pattern"], R.loose), **({"else": [put(p, R.loose) for p in r["else"]]} if r.get("else") else {}),
              **{k: put(str(r[k]), str) for k in ("limit", "after", "until") if r.get(k)}} for r in job.reads]
    return _tidy_inputs(replace(job, steps=[in_step(s) for s in job.steps], reads=reads, answer=put(job.answer, str), line=put(job.line, str)))


def _make_input(job: W.WebJob, c: dict[str, Any]) -> W.WebJob:
    """A text that is asked for every time. The one of now is its example."""
    n = _step_of(job, c)
    f = fact(job, n)
    if f["kind"] not in ("type", "choose", "tick") or f.get("input"):
        raise FlowError("this step has no text that could change")
    name = input_name(str(c.get("label") or f["label"] or "text"), job.inputs)
    if f["kind"] == "tick":
        line, f = f'{job.steps[n][:job.steps[n].rindex(".")]}.setChecked("<<{name}>>");', {**f, "value": "yes" if f["on"] else "no"}
    else:
        line = _with_value(job.steps[n], f"<<{name}>>")
    steps = [*job.steps[:n], line, *job.steps[n + 1:]]
    label = " ".join(str(c.get("label") or f["label"] or name).split())[:60]
    first = {m.group(1): k for k in reversed(range(len(steps))) for m in W.HOLE.finditer(steps[k])}  # asked for in the order of the form
    made = {**job.inputs, name: {"label": label, "description": label, "example": f["value"], **({"options": o} if (o := job.choices.get(f["label"])) else {})}}
    # What the page has to say can have it in it: "Ada Park was added".
    reads = [r if "(?P<" in r["pattern"] or f["kind"] == "tick" else {**r, "pattern": R.holes(r["pattern"], {name: f["value"]}, True)} for r in job.reads]
    return replace(job, steps=steps, reads=reads, inputs=dict(sorted(made.items(), key=lambda kv: first.get(kv[0], len(steps)))))


def _label(job: W.WebJob, c: dict[str, Any]) -> W.WebJob:
    name, label = str(c.get("input")), " ".join(str(c.get("label") or "").split())[:60]
    if name not in job.inputs or not label:
        raise FlowError("there is no such field")
    return replace(job, inputs={**job.inputs, name: {**job.inputs[name], "label": label}})


def _remove(job: W.WebJob, c: dict[str, Any]) -> W.WebJob:
    """Leaves out steps, or something that is read."""
    if isinstance(c.get("read"), int):
        if not 0 <= c["read"] < len(job.reads):
            raise FlowError("there is no such check")
        gone = re.compile(W.HOLE.sub("x", job.reads[c["read"]]["pattern"])).groupindex
        reads = [r for k, r in enumerate(job.reads) if k != c["read"]]
        answer = job.answer if not any(f"<<{g}>>" in job.answer for g in gone) else ""
        return replace(job, reads=reads, answer=answer)
    drop = {n for n in c.get("steps", [c.get("step")]) if isinstance(n, int)}
    if not drop:
        raise FlowError("there is no such step")
    if 0 in drop or not drop <= set(range(len(job.steps))):
        raise FlowError("the first step opens the page: a flow cannot do without it")
    if any(r["first"] <= n <= r["last"] for r in job.repeat for n in drop):
        raise FlowError("this step belongs to a list and cannot be taken out alone")
    out = W.without(job, drop)
    moved = {n: k for k, n in enumerate(x for x in range(len(job.steps)) if x not in drop)}
    return _tidy_inputs(replace(out, repeat=[{**r, "first": moved[r["first"]], "last": moved[r["last"]]} for r in job.repeat]))


def _url(job: W.WebJob, c: dict[str, Any]) -> W.WebJob:
    n, url = _step_of(job, c), str(c.get("url") or "").strip()
    to = urlparse(url)
    if fact(job, n)["kind"] != "open" or to.scheme not in ("http", "https") or not to.hostname:
        raise FlowError("this is not the address of a page: it begins with https://")
    return replace(job, steps=[*job.steps[:n], f"await page.goto({json.dumps(url, ensure_ascii=False)});", *job.steps[n + 1:]],
                   site=to.netloc if n == 0 and not any("<<login." in s for s in job.steps) else job.site)


def _reopen(job: W.WebJob, c: dict[str, Any]) -> W.WebJob:
    """Whether a saved record is opened again and compared. Switched on, it looks for the place anew."""
    return replace(job, reopen={**({} if c.get("on") else {"off": True}), **({"fine": f} if (f := job.reopen.get("fine")) else {})})


def _fine(job: W.WebJob, c: dict[str, Any]) -> W.WebJob:
    """The site is right about these fields: they are not compared any more. Without a field: the record cannot be found again, and that is fine."""
    names = [str(n) for n in c.get("fields") or [] if n]
    if not names:
        return _reopen(job, {"on": False})
    return replace(job, reopen={**job.reopen, "fine": sorted({*job.reopen.get("fine", []), *names})})


def _check(job: W.WebJob, c: dict[str, Any]) -> W.WebJob:
    """A text that has to be on the page at the end: then the run counts as done."""
    from nightskill.studio.reading import loose

    text = " ".join(str(c.get("text") or "").split())
    if len(text) < 3:
        raise FlowError("say a few words that the page shows when it worked")
    return replace(job, reads=[*job.reads, {"step": len(job.steps) - 1, "pattern": loose(text)}])
