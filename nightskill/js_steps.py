"""The Playwright code a browser agent ran, as data. `await page.getByRole('button', { name: 'Save' }).click();` becomes a
chain of calls whose texts can hold inputs. Nothing of it is ever evaluated as code."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


class NotUnderstood(ValueError):
    """A line of code that is more than a chain of calls with plain arguments."""


@dataclass
class Regex:
    pattern: str
    flags: str = ""


Call = tuple[str, list[Any]]
_WORD = re.compile(r"[A-Za-z_$][\w$]*")
_NUMBER = re.compile(r"-?\d+(\.\d+)?")
_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", "v": "\v", "0": "\0"}


class _Reader:
    def __init__(self, text: str) -> None:
        self.text, self.at = text, 0

    def space(self) -> None:
        while self.at < len(self.text) and self.text[self.at].isspace():
            self.at += 1

    def peek(self) -> str:
        self.space()
        return self.text[self.at:self.at + 1]

    def take(self, sign: str) -> None:
        if self.peek() != sign:
            raise NotUnderstood(f"expected {sign} at {self.text[self.at:self.at + 30]!r}")
        self.at += 1

    def word(self) -> str:
        self.space()
        if not (m := _WORD.match(self.text, self.at)):
            raise NotUnderstood(f"expected a name at {self.text[self.at:self.at + 30]!r}")
        self.at = m.end()
        return m.group()

    def string(self) -> str:
        quote, out = self.peek(), []
        self.at += 1
        while True:
            if self.at >= len(self.text):
                raise NotUnderstood("a text without its end")
            c = self.text[self.at]
            self.at += 1
            if c == quote:
                return "".join(out)
            if quote == "`" and c == "$" and self.text[self.at:self.at + 1] == "{":
                raise NotUnderstood("a text with code in it")
            if c != "\\":
                out.append(c)
                continue
            e = self.text[self.at:self.at + 1]
            self.at += 1
            if e in ("x", "u") and (m := re.compile(r"\{([0-9a-fA-F]+)\}|([0-9a-fA-F]{%d})" % (2 if e == "x" else 4)).match(self.text, self.at)):
                self.at = m.end()
                out.append(chr(int(m.group(1) or m.group(2), 16)))
            elif e != "\n":
                out.append(_ESCAPES.get(e, e))

    def regex(self) -> Regex:
        m = re.compile(r"/((?:\\.|\[(?:\\.|[^\]\\])*\]|[^/\\\n])+)/([a-z]*)").match(self.text, self.at)
        if not m:
            raise NotUnderstood("a pattern without its end")
        self.at = m.end()
        return Regex(m.group(1), m.group(2))

    def value(self) -> Any:
        c = self.peek()
        if c and c in "'\"`":
            return self.string()
        if c == "/":
            return self.regex()
        if c == "[":
            return self.items("[", "]", self.value)
        if c == "{":
            def pair() -> tuple[str, Any]:
                key = self.string() if self.peek() in ("'", '"') else self.word()
                self.take(":")
                return key, self.value()
            return dict(self.items("{", "}", pair))
        if m := _NUMBER.match(self.text, self.at):
            self.at = m.end()
            return float(m.group()) if "." in m.group() else int(m.group())
        word = self.word()
        if word in ("true", "false", "null", "undefined"):
            return {"true": True, "false": False}.get(word)
        if word == "page":
            return self.chain()
        raise NotUnderstood(f"the value {word}")

    def items(self, opens: str, closes: str, read: Any) -> list[Any]:
        self.take(opens)
        out = []
        while self.peek() != closes:
            out.append(read())
            if self.peek() != closes:
                self.take(",")
        self.at += 1
        return out

    def chain(self) -> list[Call]:
        calls: list[Call] = []
        while self.peek() == ".":
            self.at += 1
            name = self.word()
            calls.append((name, self.items("(", ")", self.value) if self.peek() == "(" else []))
        return calls


def statements(code: str) -> list[str]:
    """The lines of a code block, one for each `await page...;`."""
    return [s for s in re.split(r"(?m)^(?=\s*(?:const |let |await |page\.))", code.strip()) if s.strip()]


def parse(line: str) -> list[Call]:
    """`await page.a('x').b();` as [("a", ["x"]), ("b", [])]."""
    r = _Reader(re.sub(r"^\s*(await\s+)?", "", line))
    if r.word() != "page":
        raise NotUnderstood(line.strip()[:80])
    calls = r.chain()
    r.space()
    if not calls or r.text[r.at:].strip() not in ("", ";"):
        raise NotUnderstood(line.strip()[:80])
    return calls


def texts(value: Any, change: Any) -> Any:
    """The same data with `change` applied to every text in it."""
    if isinstance(value, str):
        return change(value)
    if isinstance(value, Regex):
        return Regex(change(value.pattern), value.flags)
    if isinstance(value, list):
        return [texts(v, change) for v in value]
    if isinstance(value, tuple):
        return (value[0], texts(value[1], change))
    if isinstance(value, dict):
        return {k: texts(v, change) for k, v in value.items()}
    return value
