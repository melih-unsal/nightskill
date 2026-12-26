"""Makes the flows to start with (src/gallery.ts). Each only reads a public page, and one that does not run here does not get in:

    python studio/gallery.py          runs all of them and writes the file
    python studio/gallery.py --check  runs those of the file, to find what a site changed"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

from nightskill import share
from nightskill import web_job as W

OUT = Path(__file__).parent / "src" / "gallery.ts"
HEAD = """// Flows to start with. Each only reads a public page. Written by studio/gallery.py, which runs each of them first.
export type Sample = { id: string; title: { en: string; tr: string }; about: { en: string; tr: string }; hosts: string[]; link: { en: string; tr: string } };
"""
# id, titles, what it does, its steps, what it reads, inputs as name -> (label en, label tr, example en, example tr)
SAMPLES = [
    ("euro-rate", ("Euro rate", "Euro kuru"), ("The euro in any currency, from the European Central Bank.", "Euronun istedi\u011fin para birimindeki kar\u015f\u0131l\u0131\u011f\u0131, Avrupa Merkez Bankas\u0131ndan."),
     ["await page.goto('https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html');"],
     {"pattern": r'^link "<<currency|upper>>"\nurl: .*\ncell\nlink ".*"\nurl: .*\ncell.*\nlink "(?P<rate>[\d.,]+)"'}, "1 EUR = <<rate>> <<currency|upper>>", "", {"currency": ("Currency", "Para birimi", "USD", "TRY")}),
    ("weather", ("Weather now", "\u015eu anki hava"), ("The weather in a city, from wttr.in.", "Bir \u015fehirdeki hava, wttr.in sitesinden."),
     ["await page.goto('https://wttr.in/<<city|url>>?format=3&m');"],
     {"pattern": r"^(?P<weather>.+: .*\d+\s*\u00b0C)"}, "<<weather>>", "", {"city": ("City", "\u015eehir", "Berlin", "Ankara")}),
    ("find-books", ("Find books", "Kitap ara"), ("The first five books about something, from Open Library.", "Bir konudaki ilk be\u015f kitap, Open Library'den."),
     ["await page.goto('https://openlibrary.org/search?q=<<topic|plus>>');"],
     {"pattern": r'^heading \[level=3\]\nlink "(?P<title>.+)"\nurl: .*\nby\nlink "(?P<author>.+)"', "many": True, "limit": "5"}, "", "<<title>>, <<author>>", {"topic": ("Topic", "Konu", "gardening", "Istanbul")}),
    ("tech-headlines", ("Tech headlines", "Teknoloji ba\u015fl\u0131klar\u0131"), ("The first ten titles of Hacker News.", "Hacker News'in ilk on ba\u015fl\u0131\u011f\u0131."),
     ["await page.goto('https://news.ycombinator.com/');"],
     {"pattern": r'^url: vote\?id=\d+&how=up&goto=news\ncell\nlink "(?P<title>.+)"', "many": True, "limit": "10"}, "", "<<n>>. <<title>>", {}),
]


def jobs(sample: tuple) -> dict[str, W.WebJob]:
    name, titles, about, steps, read, answer, line, inputs = sample
    return {lang: W.WebJob(name=name, title=titles[n], description=about[n], site=steps[0].split("/")[2], steps=steps, reads=[{"step": 0, **read}], answer=answer, line=line,
                           inputs={k: {"description": v[n], "example": v[2 + n]} for k, v in inputs.items()}) for n, lang in enumerate(("en", "tr"))}


async def tried(all_jobs: list[W.WebJob]) -> list[str]:
    """The answer of each, or the reason that there is none."""
    async def one(job: W.WebJob) -> str:
        try:
            said = await W.run(job, {n: v.get("example", "") for n, v in job.inputs.items()}, browser)
        except W.WebJobError as exc:
            return f"FAILED {exc}"
        return f"FAILED {said}" if "Not complete" in said or not said.strip() else said
    browser = W.Browser()
    try:
        await browser.start()
        return await asyncio.gather(*map(one, all_jobs))
    finally:
        await browser.close()


def main() -> int:
    check = "--check" in sys.argv
    if check:
        text = OUT.read_text(encoding="utf-8")
        listed = [share.get(link) for s in json.loads(text[text.index("= [") + 2:].rstrip().rstrip(";")) for link in s["link"].values()]
    else:
        listed = [share.ready(job)[0] for s in SAMPLES for job in jobs(s).values()]
    said = asyncio.run(tried(listed))
    for job, answer in zip(listed, said, strict=True):
        print(f"{job.title}: {answer}\n")
    if any(a.startswith("FAILED") for a in said):
        return 1
    if not check:
        rows = [{"id": s[0], "title": dict(zip(("en", "tr"), s[1], strict=True)), "about": dict(zip(("en", "tr"), s[2], strict=True)), "hosts": share.hosts(made["en"]),
                 "link": {k: share.link(share.ready(j)[0]) for k, j in made.items()}} for s in SAMPLES for made in [jobs(s)]]
        OUT.write_text(f"{HEAD}export const GALLERY: Sample[] = {json.dumps(rows, indent=1, ensure_ascii=False)};\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
