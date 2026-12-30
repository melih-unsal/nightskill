"""Which column of a table goes to which input: by its name, by what you chose the last time, or as a guess from the values. No model is asked here.

What `known` says is used as it is. What `guess` says is only shown to a person, who looks at it before anything runs."""

from __future__ import annotations

import json
import re
from typing import Any

from nightskill import table_run as T
from nightskill import web_job as W
from nightskill.studio import home

MONEY = "[$\u20ac\u00a3\u20ba\u00a5]"
KINDS = (("yes or no", "(?i:yes|no|true|false|evet|hay[\u0131i]r)"), ("time", r"\d{1,2}:\d{2}(?::\d{2})?(?: ?[AaPp][Mm])?"), ("email", r"[^@\s]+@[^@\s]+\.[^@\s]+"), ("link", r"https?://\S+|www\.\S+"),
         ("date", r"\d{4}[-./]\d{1,2}[-./]\d{1,2}|\d{1,2}[-./]\d{1,2}[-./](?:\d{4}|\d{2})|\d{1,2}\.? [^\W\d]{3,}\.? \d{4}|[^\W\d]{3,}\.? \d{1,2},? \d{4}"),
         ("phone", r"(?:\+|0|\()[\d\s()./-]{7,}\d"), ("number", rf"[-+]?{MONEY}?\s?\d[\d.,\s]*(?:%|{MONEY}|[A-Z]{{3}})?"))
PLUS = " + "
LOOK = 500  # rows are enough to see what a column holds


def kind(text: str) -> str:
    """What a value is: an email, a link, a date, a phone, a number or a text. Nothing for an empty one."""
    text = text.strip()
    return next((k for k, pattern in KINDS if re.fullmatch(pattern, text)), "text") if text else ""


def _form(text: str, letters: bool = True) -> str:
    """How a code is made up, such as "inv/9/9", or "a/9/9" without its letters. Nothing for what is no code."""
    text = text.strip()
    if kind(text) != "text" or " " in text or not re.search(r"\d", text) or not re.search(r"[^\W\d_]", text):
        return ""
    said = re.sub(r"\d+", "9", text.casefold())
    return said if letters else re.sub(r"[^\W\d_]+", "a", said)


def _plain(name: str) -> str:
    """The name of a column or an input without what is in brackets behind it, such as a unit or a format."""
    return T._key(re.sub(r"\([^()]*\)", " ", name)) or T._key(name)


# Words for the same thing in the languages of the app and of its users. What they find is a guess that a person looks at.
SAME = {word: said.split()[0] for said in (
    "name ad adi isim ismi nom nombre vorname prenom forename", "customer client musteri kunde cliente contact kisi", "surname lastname soyad soyadi nachname apellido apellidos cognome", "phone telephone telefon tel mobile gsm cep telefono",
    "email mail", "address adres adresi adresse direccion", "city sehir il stadt ville ciudad", "district ilce", "country ulke land pays pais", "postcode zip postal posta plz",
    "company firma sirket organization organisation unvan empresa", "date tarih tarihi datum fecha", "time saat saati zeit uhrzeit hora", "amount tutar tutari sum total toplam betrag",
    "price fiyat fiyati preis prix precio", "quantity qty miktar miktari adet menge", "note not notes comment comments remark remarks instruction instructions message aciklama yorum mesaj notiz",
    "description summary ozet beschreibung", "size boyut beden grosse", "color colour renk", "product item urun artikel producto", "code kod kodu sku", "invoice fatura rechnung factura",
    "category kategori", "status durum durumu", "title baslik konu subject", "tax vergi", "delivery teslimat teslim shipping kargo", "stock stok") for word in said.split()}
FILLS = frozenset("the a of for your please no number numarasi numara preferred full in and ve".split())


def about(name: str) -> frozenset[str]:
    """What a name says, whatever the language: "Telefon No" and "Telephone" are both the phone."""
    said = re.sub(r"\be[- ]?(?:mail|posta)(?:si|n)?\b", "email", T.fold(re.sub(r"\([^()]*\)", " ", name)))
    said = re.sub(r"\b(?:last|family|second) ?name\b", "surname", re.sub(r"\b(?:first|given) ?name\b", "name", said))
    return frozenset(SAME.get(w, w) for w in re.findall(r"[^\W_]+", said) if w not in FILLS)


def pairs(names: list[str]) -> list[str]:
    """Two columns that a site has one field for, as one: "First Name + Last Name"."""
    first, last = [c for c in names if about(c) - {"customer"} == {"name"}], [c for c in names if about(c) - {"customer"} == {"surname"}]
    return [f"{first[0]}{PLUS}{last[0]}"] if len(first) == len(last) == 1 else []


def parts(column: str, names: list[str]) -> list[str]:
    """The columns of the table that a choice stands for. None when it is not there."""
    return [column] if column in names else both if len(both := column.split(PLUS)) > 1 and all(c in names for c in both) else []


def joined(rows: list[dict[str, str]], used: Any, names: list[str]) -> list[dict[str, str]]:
    """The rows, also with what stands in two columns as one text."""
    more = {c: of for c in used if len(of := parts(c, names)) > 1}
    return [{**r, **{c: " ".join(r[p] for p in of if r[p]) for c, of in more.items()}} for r in rows] if more else rows


def whole_names(job: W.WebJob, names: list[str]) -> dict[str, str]:
    """{input: two columns} for a field that takes a name and a surname, when the table has one column for each. What a person chose before is left alone."""
    says, chosen = {n: about(_label(job, n)) - {"customer"} for n in job.inputs}, home.read_json(_file(), {}).get(job.name, {})
    if not (both := pairs(names)) or {"surname"} in says.values():
        return {}
    wants = [n for n, s in says.items() if s == {"name", "surname"} or s == {"name"} and " " in (str(job.inputs[n].get("example") or " ").strip() or " ")]
    return {wants[0]: both[0]} if len(wants) == 1 and not parts(chosen.get(wants[0], ""), names) else {}


def _label(job: W.WebJob, name: str) -> str:
    return str(job.inputs[name].get("label") or name)


def _file() -> Any:
    return home.folder() / "columns.json"


def remember(job: W.WebJob, columns: dict[str, str]) -> None:
    """What a person ran the table with. The next table of this flow gets the same."""
    home.write(_file(), json.dumps({**home.read_json(_file(), {}), job.name: columns}, ensure_ascii=False, indent=1))


def gone(flow: str) -> None:
    all_ = home.read_json(_file(), {})
    if all_.pop(flow, None) is not None:
        home.write(_file(), json.dumps(all_, ensure_ascii=False, indent=1))


def known(job: W.WebJob, names: list[str], aside: frozenset[str] = frozenset()) -> dict[str, str]:
    """{input: column} that is sure: chosen by you before, or of the same name. `aside`: columns that only a person chooses."""
    match = {n: c for n, c in home.read_json(_file(), {}).get(job.name, {}).items() if n in job.inputs and parts(c, names)}
    names = [c for c in names if c not in aside]
    keys = {T._key(c): c for c in names}
    match |= {n: c for n in job.inputs if n not in match and (c := keys.get(T._key(n)) or keys.get(T._key(_label(job, n))))}
    plain: dict[str, list[str]] = {}  # `Amount (USD)` is `Amount`, when nothing else is
    for c in names:
        if c not in match.values():
            plain.setdefault(_plain(c), []).append(c)
    wants = {n: _plain(_label(job, n)) for n in job.inputs if n not in match}
    return match | {n: plain[k][0] for n, k in wants.items() if len(plain.get(k, [])) == 1 and list(wants.values()).count(k) == 1}


def kinds(names: list[str], rows: list[dict[str, str]]) -> dict[str, str]:
    """What each column holds. A column without a value is not in it."""
    out = {}
    for c in names:
        seen = [k for r in rows[:LOOK] if (k := kind(r[c]))]
        if seen:
            most = max(sorted(set(seen)), key=seen.count)
            out[c] = most if seen.count(most) >= 0.9 * len(seen) else "text"
    return out


def guess(job: W.WebJob, names: list[str], rows: list[dict[str, str]], match: dict[str, str]) -> dict[str, str]:
    """{input: column} for what `known` left open, from the values that the flow was taught with. Two that could be meant are left to the person."""
    holds = kinds([c for c in names if c not in match.values()], rows)
    wants = {n: str(v.get("example") or "") for n, v in job.inputs.items() if n not in match and not v.get("list")}
    out: dict[str, str] = {}

    def take(pairs: list[tuple[str, str]]) -> None:
        """Only those of which both sides are in no other pair."""
        left, right = [n for n, _ in pairs], [c for _, c in pairs]
        for n, c in pairs:
            if left.count(n) == 1 and right.count(c) == 1:
                out[n] = c
                del wants[n], holds[c]

    said = {c: {T.fold(r[c].strip()) for r in rows[:LOOK]} for c in holds}
    choices = {n: {T.fold(o.strip()) for o in job.inputs[n].get("options", [])} for n in wants}
    take([(n, c) for n in list(wants) for c in list(holds) if choices[n] and said[c] - {""} <= choices[n]])  # only what the site offers there
    take([(n, c) for n, e in wants.items() if len(e) >= 3 and kind(e) not in ("number", "date") for c in holds if T.fold(e.strip()) in said[c]])
    # INV/2026/00032 for a field that was taught with INV/2026/00007. A field that finds a record is often just called "Search".
    take([(n, c) for n, e in wants.items() if _form(e) for c in holds if {_form(r[c]) for r in rows[:LOOK] if r[c].strip()} == {_form(e)}])
    take([(n, c) for n, e in wants.items() if _form(e) for c in holds if {_form(r[c], False) for r in rows[:LOOK] if r[c].strip()} == {_form(e, False)}])  # TB-PIN-003 for one taught with CH-OAK-001
    take([(n, c) for n, e in wants.items() for c, k in holds.items() if kind(e) == k != "text"])
    says, heads = {n: about(_label(job, n)) for n in wants}, {c: about(c) for c in names if c in holds or not any(r[c] for r in rows[:LOOK])}
    holds |= {c: "" for c in heads if c not in holds and c not in match.values() and c not in out.values()}  # a column of notes can be empty
    take([(n, c) for n in list(wants) for c in list(holds) if says[n] and says[n] == heads[c]])
    take([(n, c) for n in list(wants) for c in list(holds) if says[n] and heads[c] and (says[n] < heads[c] or heads[c] < says[n])])
    holds = {c: k for c, k in holds.items() if k}
    if len(wants) == len(holds) == 1:
        (n, e), (c, k) = *wants.items(), *holds.items()
        if kind(e) in ("", k):
            out[n] = c
    return out
