"""What the user typed after `nightskill learn`, turned into an app to learn, in the terminal.

    nightskill learn calculator          a configured app: starts right away
    nightskill learn calculater          a typo: "Did you mean calculator (Galculator)?" (no model call)
    nightskill learn "paint program"     a description: the app finder (the same one as the Runs page) answers
                                         with candidates, "did you mean ...?", and installs one only after a yes
    nightskill learn https://some.site   a link: a web app

The free part (exact names and typos) runs here, against config/apps.yaml and data/apps.user.yaml. Everything
else goes to the API's app finder (/api/apps/find), which may make one or two small model calls.
"""

from __future__ import annotations

import difflib
import re
from typing import Any

URL_RE = re.compile(r"^(https?://|www\.)\S+$", re.I)
STOP = {"a", "an", "the", "app", "application", "program", "tool", "my", "for", "of", "to", "and", "with"}


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


def words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if w not in STOP and len(w) > 1}


def is_url(text: str) -> bool:
    return bool(URL_RE.match((text or "").strip()))


def score(query: str, name: str, spec: dict[str, Any]) -> float:
    """How well `query` names the app: 1.0 for its exact name or title, 0.95 for its name without a version
    number (gimp for gimp-2.10), about 0.8 for a typo, 0.7 when every word of the query is in the app's title or
    goal ("calc" for LibreOffice Calc)."""
    q = norm(query)
    if not q:
        return 0.0
    title = spec.get("title") or name
    exact = {norm(name), norm(title), norm(re.sub(r"\(.*?\)", "", title))}
    if q in exact:
        return 1.0
    # the program without its version: "gimp" for gimp-2.10 and for the name it is saved under (gimp-2-10),
    # "python" for python3.12
    if q in {norm(re.sub(r"([-_ .]?v?\d+)+$", "", n)) for n in (name, title)}:
        return 0.95
    best = max(difflib.SequenceMatcher(None, q, n).ratio() for n in exact if n)
    qw = words(query)
    about = words(title) | words(name.replace("-", " ")) | words(spec.get("goal") or "")
    if qw and qw <= about:
        best = max(best, 0.7 if qw & (words(title) | words(name.replace("-", " "))) else 0.6)
    return round(best, 3)


def close_apps(query: str, apps: dict[str, dict[str, Any]], kind: str | None = None,
               cutoff: float = 0.6, limit: int = 3) -> list[tuple[str, float]]:
    """Configured apps the query may mean, best first: [(name, score)]."""
    scored = [(n, score(query, n, a)) for n, a in apps.items() if kind is None or a.get("kind", "desktop") == kind]
    scored = [x for x in scored if x[1] >= cutoff]
    return sorted(scored, key=lambda x: -x[1])[:limit]


def describe_candidate(c: dict[str, Any]) -> str:
    """One line for a candidate of the app finder."""
    where = {"config": "ready", "installed": "installed in the sandbox", "apt": f"install with apt ({c.get('package')})",
             "web": "web app", "deb": "download and install the .deb"}.get(c.get("source", ""), c.get("source", ""))
    detail = (c.get("description") or c.get("reason") or "").strip().replace("\n", " ")
    return f"{c.get('title')} [{where}]" + (f": {detail[:90]}" if detail else "")
