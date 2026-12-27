"""What an agent is asked before a flow is tried again, and the names in its answer."""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from nightskill.config import _base_settings
from nightskill.studio.hands import Hands, HandsError

PAGE = """<!doctype html><title>Club</title><main><label>Full name<input id=name></label> <button id=go>Go ahead</button><p id=said></p></main><script>
const $ = s => document.getElementById(s);
$('go').onclick = async () => { const r = await fetch('/leave', { method: 'POST', body: $('name').value }); $('said').textContent = 'Number: ' + (await r.json()); };
</script>"""


@pytest.fixture
def club(tmp_path, monkeypatch) -> Iterator[tuple[str, list]]:
    monkeypatch.setattr(_base_settings(), "data_dir", tmp_path / "data")
    monkeypatch.setenv("NIGHTSKILL_STUDIO_HEADLESS", "1")
    got: list = []

    class Site(BaseHTTPRequestHandler):
        def _send(self, body: str) -> None:
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(body.encode())

        def do_GET(self) -> None:  # noqa: N802
            self._send(PAGE)

        def do_POST(self) -> None:  # noqa: N802
            got.append(self.rfile.read(int(self.headers["Content-Length"])).decode())
            self._send(json.dumps(4711))

        def log_message(self, *a: object) -> None:
            pass
    server = ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}/", got
    server.shutdown()


async def _leave(url: str) -> Hands:
    h = Hands()
    await h.open(url)
    await h.fill([{"ref": h._snap.split('textbox "Full name"')[1].split("[ref=")[1].split("]")[0], "value": "Dana Reed"}])
    await h.click(h._snap.split('button "Go ahead"')[1].split("[ref=")[1].split("]")[0])
    return h


HOW = {"title": "Leave", "inputs": [{"label": "Full name", "value": "Dana Reed"}], "read": [{"name": "number", "value": "4711"}], "answer": "{name} is out: {number}"}


async def test_a_flow_that_reads_and_sends_is_not_done_twice(club) -> None:
    url, got = club
    h = await _leave(url)
    try:
        with pytest.raises(HandsError, match="sent something to /leave.*changes=true"):
            await h.save(**HOW)
        assert got == ["Dana Reed"]
        job, said = await h.save(**HOW, changes=True)
        assert job.acts and got == ["Dana Reed"] and "not tried again" in said
        assert job.answer == "<<full_name>> is out: <<number>>"
    finally:
        await h.close()


async def test_a_page_that_only_looks_up_is_tried_when_the_agent_says_so(club) -> None:
    url, got = club
    h = await _leave(url)
    try:
        job, said = await h.save(**HOW, changes=False)
        assert not job.acts and job.tried and len(got) == 2 and "Dana Reed is out: 4711" in said
    finally:
        await h.close()


async def test_a_name_that_the_answer_cannot_mean_is_told(club) -> None:
    url, _ = club
    h = await _leave(url)
    try:
        with pytest.raises(HandsError, match="{phone}.*There are: number, full_name"):
            h.job("Leave", inputs=HOW["inputs"], read=HOW["read"], answer="{phone} is gone")
    finally:
        await h.close()
