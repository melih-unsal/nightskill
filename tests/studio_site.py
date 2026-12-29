"""A small site for the Studio tests: a sign-in, a customer form with a list, a rate page, and a link that opens a window."""

from __future__ import annotations

import html
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

LOGIN = "<form method=post action=/login><label>User <input name=u></label><label>Password <input type=password name=p></label><button>Sign in</button></form>"
FORM = """<h1>Add customer</h1><form method=post action=/save><label for=n>Name:</label><input id=n name=name>
<label>Email: <input name=email type=email></label><input name=city placeholder="City">
<label for=s>Status:</label><select id=s name=status><option>New</option><option>Lead</option></select>
<label><input type=checkbox name=vip> VIP</label> <button>Save</button></form>"""


TOWNS = {"/town/Rome": "<p>by the Tiber</p><p>2800000 people</p><p>Its river</p><p>Tevere</p>",
         "/town/Oslo": "<p>by a fjord</p><p>700000 people</p><p>The water</p><p>Oslofjord</p>"}

# The same fact on pages that are laid out in another way, as the towns of an encyclopedia are.
FACTS = {"Bursa": '<tr><th colspan=2>Population (2024)<sup>[5]</sup></th></tr><tr><th scope=row>&bull; <a href=/p>Province</a></th><td>3,238,618</td></tr>',
         "Berlin": '<tr><th colspan=2>Population (2022 census)</th></tr><tr><th scope=row>&bull; City/State</th><td>3,596,999</td></tr><tr><th scope=row>&bull; Rank</th><td>1</td></tr>',
         "Paris": '<tr><th scope=row>Population (Jan 2026)</th><td>2,047,602</td></tr>',
         "Bern": '<tr><th scope=row>People there</th><td>137,000</td></tr>'}


class Site:
    def __init__(self, login: bool = False) -> None:
        self.saved: list[dict[str, str]] = []
        self.rate, self.login = "0.89", login
        self.posts = self.tries = 0
        self.more = ""  # what comes below the facts
        self.busy = 0  # the status with which it turns a visit away
        self.form = FORM  # a test may change it, as a site does
        site = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_: object) -> None:
                pass

            def page(self, body: str, status: int = 200, **headers: str) -> None:
                raw = f"<!doctype html><meta charset=utf-8><title>Test</title><body>{body}".encode()
                self.send_response(status)
                self.send_header("content-type", "text/html; charset=utf-8")
                self.send_header("content-length", str(len(raw)))
                for k, v in headers.items():
                    self.send_header(k.replace("_", "-"), v)
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self) -> None:
                path = urlparse(self.path).path
                if site.login and "in=1" not in self.headers.get("cookie", "") and path != "/login":
                    return self.page("", 302, location="/login")
                pages = {
                    "/login": LOGIN,
                    "/": "<a href=/add>Add customer</a> <a href=/rates target=_blank>Rates</a> <a href=/list>List</a>",
                    "/add": site.form,
                    "/rates": f"<h1>Rates</h1><table><tr><th>Currency<th>Rate<tr><td>Euro<td>{site.rate}<tr><td>Pound<td>0.77</table>",
                    "/list": "<h1>Customers</h1><ul>" + "".join(f"<li>{html.escape(c['name'])} <button aria-label='Delete {html.escape(c['name'])}'>x</button></li>" for c in site.saved) + "</ul>",
                }
                if path == "/facts":
                    if site.busy:
                        return self.page("<h1>Error</h1><p>Too many requests</p>", site.busy)
                    name = parse_qs(urlparse(self.path).query).get("q", [""])[0]
                    return self.page(f"<form><label>Town <input name=q></label></form><h1>{html.escape(name)}</h1><table><tr><th scope=row>Elevation</th><td>34 m</td></tr>{FACTS.get(name, '')}</table>{site.more}")
                if path in TOWNS:
                    return self.page(TOWNS[path])
                self.page(pages.get(path, "nothing here"), 200 if path in pages else 404)

            def do_POST(self) -> None:
                data = {k: v[0] for k, v in parse_qs(self.rfile.read(int(self.headers["content-length"])).decode()).items()}
                site.posts += 1
                site.tries += self.path == "/login"
                if self.path == "/login":
                    good = data.get("u") == "ada" and data.get("p") == "open sesame"
                    return self.page("", 302, location="/", set_cookie="in=1; Path=/") if good else self.page(f"Wrong password{LOGIN}", 200)
                if self.path == "/search":
                    return self.page(TOWNS.get(f"/town/{data.get('town')}", "nothing"))
                if not data.get("name"):
                    return self.page("<p>Name is required</p>" + site.form)
                site.saved.append(data)
                self.page(f"<div role=status>Customer {html.escape(data['name'])} was added successfully.</div>{site.form}")

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.server.shutdown()
