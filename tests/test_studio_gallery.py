"""The flows that the app offers to start with: they only read, on public sites, and the links are whole."""

import json
from pathlib import Path

from nightskill import share

GALLERY = Path(__file__).parents[1] / "studio" / "src" / "gallery.ts"


def test_each_flow_only_reads_a_public_page():
    text = GALLERY.read_text(encoding="utf-8")
    samples = json.loads(text[text.index("= [") + 2:].rstrip().rstrip(";"))
    assert len({s["id"] for s in samples}) == len(samples) >= 4
    for sample in samples:
        for lang, link in sample["link"].items():
            job = share.get(link)
            assert job.title == sample["title"][lang] and job.reads and not job.acts
            assert share.hosts(job) == sample["hosts"] and not any(map(share.private, share.hosts(job)))
            assert not any("<<login." in s or "evaluate" in s for s in job.steps)
            assert all(v.get("example") for v in job.inputs.values())
