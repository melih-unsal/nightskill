"""The 10 benchmark tasks, their starting state and the script that checks each one (no model judges a result)."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

CRM_URL = "http://127.0.0.1:8091/admin/"
TODO_URL = "http://127.0.0.1:8097/"

# The demo CRM's seed (nightskill/demo/acme_crm/crm/management/commands/seed.py), as the checks see it.
SEED_CUSTOMERS = {
    "Ada Lovelace": ("ada@analytical.io", "Analytical Engines", "London", "active"),
    "Alan Turing": ("alan@bletchley.org", "Bletchley Park", "Manchester", "active"),
    "Grace Hopper": ("grace@cobol.dev", "Navy Labs", "Arlington", "active"),
    "Linus Torvalds": ("linus@kernel.example", "Kernel Co", "Portland", "lead"),
    "Margaret Hamilton": ("margaret@apollo.space", "Apollo Software", "Boston", "active"),
    "Dennis Ritchie": ("dennis@bell.example", "Bell Labs", "Murray Hill", "churned"),
    "Barbara Liskov": ("barbara@clu.example", "CLU Systems", "Boston", "lead"),
    "Ken Thompson": ("ken@unix.example", "Unix Tools", "Murray Hill", "active"),
    "Hedy Lamarr": ("hedy@spread.example", "Spread Spectrum", "Vienna", "lead"),
    "Tim Berners-Lee": ("tim@www.example", "World Wide Web", "Geneva", "active"),
}
SEED_ORDERS = {
    "Difference Engine": "paid", "Bombe": "shipped", "Compiler licence": "new", "Guidance computer": "paid",
    "C manual": "cancelled", "Unix tapes": "new", "Web server": "shipped", "Punch cards": "new",
}


@dataclass
class State:
    """What the checks read after a run: the CRM database of the run's browser, the todo list, the final answer."""

    answer: str = ""
    customers: dict[str, tuple] | None = None  # name -> (email, company, city, status); None: no CRM session
    orders: dict[str, str] | None = None  # product -> status
    todos: list[dict] | None = None  # [{"title": ..., "done": ...}]


@dataclass
class Task:
    id: int
    app: str  # crm | todo
    prompt: str
    check: Callable[[State], tuple[bool, str]]
    seed_todos: list[dict] = field(default_factory=list)

    @property
    def url(self) -> str:
        return CRM_URL if self.app == "crm" else TODO_URL

    @property
    def app_name(self) -> str:
        return "Acme CRM, an admin panel" if self.app == "crm" else "Tasks, a todo list"


def read_crm(db: Path) -> tuple[dict[str, tuple], dict[str, str]]:
    con = sqlite3.connect(db)
    try:
        customers = {n: (e, c, t, s) for n, e, c, t, s in
                     con.execute("SELECT name, email, company, city, status FROM crm_customer")}
        orders = dict(con.execute("SELECT product, status FROM crm_order"))
    finally:
        con.close()
    return customers, orders


def _norm(s: Any) -> str:
    return " ".join(str(s).split()).casefold()


def _has(answer: str, *needles: str) -> list[str]:
    a = _norm(answer)
    return [n for n in needles if _norm(n) not in a]


def _customers_changed(st: State, expect: dict[str, tuple | None]) -> tuple[bool, str]:
    """Every customer is as seeded, except those in `expect` (None: must not exist)."""
    if st.customers is None:
        return False, "no CRM session: the app was never opened"
    want = {**SEED_CUSTOMERS, **expect}
    for name, row in want.items():
        got = st.customers.get(name)
        if row is None:
            if got is not None:
                return False, f"{name} exists"
            continue
        if got is None:
            return False, f"{name} is missing"
        if tuple(_norm(x) for x in got) != tuple(_norm(x) for x in row):
            return False, f"{name} is {got}, expected {row}"
    extra = set(st.customers) - set(want)
    if extra:
        return False, f"unexpected customers: {sorted(extra)}"
    if st.orders != SEED_ORDERS:
        return False, f"orders changed: {st.orders}"
    return True, ""


def _orders_changed(st: State, expect: dict[str, str]) -> tuple[bool, str]:
    if st.orders is None:
        return False, "no CRM session: the app was never opened"
    if st.orders != {**SEED_ORDERS, **expect}:
        return False, f"orders are {st.orders}"
    ok, why = _customers_changed(st, {})
    return (True, "") if ok or why.startswith("orders") else (False, why)


def _todos(st: State, want: list[tuple[str, bool]]) -> tuple[bool, str]:
    if st.todos is None:
        return False, "the todo list could not be read"
    got = sorted((_norm(t.get("title", "")), bool(t.get("done"))) for t in st.todos)
    if got != sorted((_norm(t), d) for t, d in want):
        return False, f"todo list is {got}"
    return True, ""


def t1(st: State) -> tuple[bool, str]:
    missing = _has(st.answer, "Torvalds", "Liskov", "Lamarr")
    if missing:
        return False, f"answer misses {missing}"
    wrong = [n for n in ("Lovelace", "Turing", "Hopper", "Hamilton", "Ritchie", "Thompson", "Berners-Lee")
             if _norm(n) in _norm(st.answer)]
    return (False, f"answer also names {wrong}") if wrong else (True, "")


def t5(st: State) -> tuple[bool, str]:
    missing = _has(st.answer, "hedy@spread.example", "Spread Spectrum")
    return (False, f"answer misses {missing}") if missing else (True, "")


def t8(st: State) -> tuple[bool, str]:
    ok, why = _todos(st, [("buy milk", False), ("call Ana", True), ("pay rent", False), ("water plants", True)])
    if not ok:
        return ok, why
    missing = _has(st.answer, "buy milk", "pay rent")
    return (False, f"answer misses {missing}") if missing else (True, "")


TASKS = [
    Task(1, "crm", "Which customers are leads? Give their names.", t1),
    Task(2, "crm", "Mark Linus Torvalds as Active.",
         lambda st: _customers_changed(st, {"Linus Torvalds": ("linus@kernel.example", "Kernel Co", "Portland",
                                                                "active")})),
    Task(3, "crm", "Add a customer: Ada Byron, ada@engine.example, company Analytical Engines, city London.",
         lambda st: _customers_changed(st, {"Ada Byron": ("ada@engine.example", "Analytical Engines", "London",
                                                           (st.customers or {}).get("Ada Byron", ("",) * 4)[3])})
         if (st.customers or {}).get("Ada Byron") else (False, "Ada Byron was not added")),
    Task(4, "crm", "Mark every Paid order as Shipped.",
         lambda st: _orders_changed(st, {"Difference Engine": "shipped", "Guidance computer": "shipped"})),
    Task(5, "crm", "What is Hedy Lamarr's email address and company?", t5),
    Task(6, "crm", "Move every customer in Boston to Cambridge.",
         lambda st: _customers_changed(st, {
             "Margaret Hamilton": ("margaret@apollo.space", "Apollo Software", "Cambridge", "active"),
             "Barbara Liskov": ("barbara@clu.example", "CLU Systems", "Cambridge", "lead")})),
    Task(7, "todo", "Add three tasks: buy milk, call Ana, pay rent.",
         lambda st: _todos(st, [("buy milk", False), ("call Ana", False), ("pay rent", False)])),
    Task(8, "todo", 'Mark "call Ana" as done, then tell me which tasks are still active.', t8,
         seed_todos=[{"title": "buy milk", "done": False}, {"title": "call Ana", "done": False},
                     {"title": "pay rent", "done": False}, {"title": "water plants", "done": True}]),
    Task(9, "todo", "Delete every completed task.",
         lambda st: _todos(st, [("buy milk", False), ("pay rent", False)]),
         seed_todos=[{"title": "buy milk", "done": False}, {"title": "call Ana", "done": True},
                     {"title": "pay rent", "done": False}, {"title": "water plants", "done": True}]),
    # The UI can do this (the customer form has an email field), but no learned tool covers it.
    Task(10, "crm", "Change Grace Hopper's email address to grace@navy.example.",
         lambda st: _customers_changed(st, {"Grace Hopper": ("grace@navy.example", "Navy Labs", "Arlington",
                                                              "active")})),
]
