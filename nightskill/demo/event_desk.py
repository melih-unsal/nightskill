"""Event Budget Desk: a made up classic ASP style web app behind a login and a 2FA code.

    python -m nightskill.demo.event_desk --port 8094

It is built the way many old back office apps are, because those are the ones that are hard to automate:

- `/Login.asp` asks for a user name and a password; then `/Verify.asp` asks for a 6 digit code "sent to your
  phone". The code is shown on `/_phone` (a stand-in for the phone; tests and recordings read it there).
- After that, `/Default.asp` is a frameset: a menu frame on top and the content frame below.
- The top menu opens on mouse over (`onmouseover`, no click handler), like old DHTML menus.
- Lists use WebForms style postback links (`javascript:__doPostBack(...)`) that submit a hidden form.
- Saving a budget line asks `confirm()`, a wrong amount answers with `alert()`.
- An invoice preview opens in a popup window (`window.open`).

There is no API: everything is a page. Sessions are cookies that last 30 days, so a browser that logged in once
(and kept its cookies) does not see the login or the code again. Nothing is stored outside the process.
"""

from __future__ import annotations

import argparse
import json
import html
import secrets
import threading
import time
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

USER = "planner@eventdesk.example"
PASSWORD = "Summer-Gala-2026"
SESSION_DAYS = 30

STYLE = """
body{font-family:Verdana,Tahoma,sans-serif;font-size:12px;margin:0;background:#f4f1e8;color:#222}
.top{background:#25476b;color:#fff;height:34px;display:flex;align-items:center;padding:0 10px;gap:2px}
.brand{font-weight:bold;font-size:14px;margin-right:18px}
td.mnu{padding:6px 14px;color:#fff;cursor:default;font-weight:bold}
td.mnu:hover{background:#3b6591}
.drop{display:none;position:absolute;top:34px;background:#fffdf5;border:1px solid #7a8ca3;min-width:170px;z-index:9}
.drop a{display:block;padding:5px 10px;color:#123;text-decoration:none}.drop a:hover{background:#dbe6f3}
.page{padding:14px 18px}h2{font-size:16px;color:#25476b;margin:0 0 10px;border-bottom:2px solid #c9b98b;padding-bottom:4px}
table.grid{border-collapse:collapse;background:#fff;min-width:560px}table.grid th{background:#d9d1b5;text-align:left;padding:4px 8px;border:1px solid #b5aa86}
table.grid td{padding:4px 8px;border:1px solid #d6cfb5}.num{text-align:right}
.box{background:#fffdf5;border:1px solid #b5aa86;padding:16px 20px;width:330px;margin:70px auto}
.box label{display:block;margin:8px 0 2px}.box input[type=text],.box input[type=password]{width:100%;box-sizing:border-box;padding:4px}
.btn{background:#e9e2cb;border:1px solid #8b7f5a;padding:3px 12px;margin-top:10px;cursor:pointer}
.err{color:#b00020;margin:6px 0}.note{color:#555}.ok{color:#256b2c}
"""


class Lab:
    """The app's state: users' sessions, the pending 2FA code, events, budget lines and invoices."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.sessions: dict[str, dict[str, Any]] = {}  # token -> {"user", "verified", "expires"}
        self.code = ""  # the last 2FA code "sent to the phone"
        self.code_for = ""  # the session token the code belongs to
        self.logins = 0  # password logins
        self.codes_asked = 0  # times a 2FA code was asked for
        self.sms: list[tuple[str, str]] = []  # (time, text): the messages "sent to the phone"
        self.events = [
            {"id": 1, "name": "Spring Product Launch", "client": "Halvorsen Foods", "date": "2027-03-18", "budget": 48000},
            {"id": 2, "name": "Annual Partner Summit", "client": "Brightline Logistics", "date": "2027-05-06", "budget": 125000},
            {"id": 3, "name": "Summer Gala Dinner", "client": "Ostrava Arts Fund", "date": "2027-07-02", "budget": 36500},
        ]
        self.lines: dict[int, list[dict[str, Any]]] = {
            1: [{"item": "Venue hire", "supplier": "Dockside Hall", "cost": 12000},
                {"item": "Catering (220 guests)", "supplier": "Saffron Kitchen", "cost": 15400}],
            2: [{"item": "Conference centre", "supplier": "Lakeview Centre", "cost": 52000},
                {"item": "AV and streaming", "supplier": "Signal Stage", "cost": 18750},
                {"item": "Hotel block (90 rooms)", "supplier": "Harbour Hotel", "cost": 31500}],
            3: [{"item": "Marquee", "supplier": "Canvas & Co", "cost": 9800}],
        }
        self.invoices = [
            {"no": "INV-2027-014", "event": 1, "supplier": "Dockside Hall", "amount": 6000, "status": "Paid"},
            {"no": "INV-2027-022", "event": 2, "supplier": "Signal Stage", "amount": 9375, "status": "Open"},
            {"no": "INV-2027-031", "event": 3, "supplier": "Canvas & Co", "amount": 4900, "status": "Open"},
        ]

    def spent(self, event_id: int) -> int:
        return sum(line["cost"] for line in self.lines.get(event_id, []))


def _page(title: str, body: str, script: str = "") -> bytes:
    return (f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{html.escape(title)}</title>"
            f"<style>{STYLE}</style><script>{script}</script></head><body>{body}</body></html>").encode()


def _money(v: float) -> str:
    return f"${v:,.0f}"


POSTBACK_JS = """function __doPostBack(target, arg){var f=document.forms['aspnetForm'];
f.__EVENTTARGET.value=target;f.__EVENTARGUMENT.value=arg;f.submit();}"""

MENU_JS = """var timer=null;
function showMenu(id){clearTimeout(timer);hideAll();document.getElementById(id).style.display='block';}
function hideMenu(){timer=setTimeout(hideAll,400);}
function keep(){clearTimeout(timer);}
function hideAll(){var d=document.querySelectorAll('.drop');for(var i=0;i<d.length;i++)d[i].style.display='none';}"""


def make_handler(lab: Lab) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args: Any) -> None:  # quiet
            pass

        # helpers -------------------------------------------------------------------------------------------

        def _session(self) -> tuple[str, dict[str, Any] | None]:
            jar = SimpleCookie(self.headers.get("Cookie", ""))
            token = jar["ASPSESSIONID"].value if "ASPSESSIONID" in jar else ""
            with lab.lock:
                s = lab.sessions.get(token)
                if s and s["expires"] < time.time():
                    lab.sessions.pop(token, None)
                    s = None
            return token, s

        def _send(self, body: bytes, status: int = 200, cookie: str = "", ctype: str = "text/html; charset=utf-8") -> None:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            if cookie:
                self.send_header("Set-Cookie", cookie)
            self.end_headers()
            self.wfile.write(body)

        def _redirect(self, to: str, cookie: str = "") -> None:
            self.send_response(302)
            self.send_header("Location", to)
            if cookie:
                self.send_header("Set-Cookie", cookie)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def _form(self) -> dict[str, str]:
            n = int(self.headers.get("Content-Length") or 0)
            data = parse_qs(self.rfile.read(n).decode(errors="replace"))
            return {k: v[0] for k, v in data.items()}

        def _signed_in(self) -> dict[str, Any] | None:
            _, s = self._session()
            return s if s and s["verified"] else None

        # routes --------------------------------------------------------------------------------------------

        def do_GET(self) -> None:  # noqa: N802
            u = urlparse(self.path)
            path, q = u.path, {k: v[0] for k, v in parse_qs(u.query).items()}
            if path == "/_phone":
                return self._send(self._phone())
            if path == "/_stats":
                stats = {"logins": lab.logins, "codes_sent": lab.codes_asked, "sessions": len(lab.sessions)}
                return self._send(json.dumps(stats).encode(), ctype="application/json")
            if path in ("/", "/Login.asp"):
                if self._signed_in():
                    return self._redirect("/Default.asp")
                return self._send(self._login_page(q.get("err", "")))
            if path == "/Verify.asp":
                _, s = self._session()
                if not s:
                    return self._redirect("/Login.asp")
                if s.get("verified"):
                    return self._redirect("/Default.asp")  # already past the code (the Back button)
                return self._send(self._verify_page(q.get("err", "")))
            if not self._signed_in():
                if path in ("/Default.asp",):
                    return self._redirect("/Login.asp")
                # A frame page opened while signed out: the whole window goes to the login, as old apps do.
                return self._send(_page("Signed out", "<script>top.location='/Login.asp'</script>"))
            if path == "/Default.asp":
                return self._send(
                    b"<!DOCTYPE html><html><head><title>Event Budget Desk</title></head>"
                    b"<frameset rows='150,*' frameborder='0'><frame name='menu' src='/Menu.asp' scrolling='no'>"
                    b"<frame name='main' src='/Home.asp'></frameset></html>")
            if path == "/Menu.asp":
                return self._send(self._menu())
            if path == "/Home.asp":
                return self._send(self._home())
            if path == "/Events.asp":
                return self._send(self._events(int(q.get("ev") or 0)))
            if path == "/Invoices.asp":
                return self._send(self._invoices())
            if path == "/InvoicePreview.asp":
                return self._send(self._invoice_preview(q.get("no", "")))
            if path == "/Logout.asp":
                token, _ = self._session()
                with lab.lock:
                    lab.sessions.pop(token, None)
                return self._send(_page("Signed out", "<script>top.location='/Login.asp'</script>"),
                                  cookie="ASPSESSIONID=; Path=/; Max-Age=0")
            self._send(_page("Not found", "<div class='page'>The page cannot be found.</div>"), status=404)

        def do_POST(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            f = self._form()
            if path == "/Login.asp":
                if f.get("txtUser", "").strip().lower() != USER or f.get("txtPassword", "") != PASSWORD:
                    return self._redirect("/Login.asp?err=1")
                token = secrets.token_hex(16)
                with lab.lock:
                    lab.logins += 1
                    lab.codes_asked += 1
                    lab.sessions[token] = {"user": USER, "verified": False, "expires": time.time() + SESSION_DAYS * 86400}
                    lab.code, lab.code_for = f"{secrets.randbelow(10**6):06d}", token
                    lab.sms.append((time.strftime("%H:%M:%S"), f"Event Budget Desk: your security code is {lab.code}"))
                cookie = f"ASPSESSIONID={token}; Path=/; Max-Age={SESSION_DAYS * 86400}; HttpOnly; SameSite=Lax"
                return self._redirect("/Verify.asp", cookie)
            if path == "/Verify.asp":
                token, s = self._session()
                if not s:
                    return self._redirect("/Login.asp")
                if token != lab.code_for or f.get("txtCode", "").strip() != lab.code:
                    return self._redirect("/Verify.asp?err=1")
                with lab.lock:
                    s["verified"] = True
                    lab.code, lab.code_for = "", ""
                return self._redirect("/Default.asp")
            if not self._signed_in():
                return self._send(_page("Signed out", "<script>top.location='/Login.asp'</script>"))
            if path == "/Events.asp":
                target, arg = f.get("__EVENTTARGET", ""), f.get("__EVENTARGUMENT", "")
                ev = int(f.get("ev") or 0)
                if target == "gvEvents" and arg.startswith("Select$"):
                    ev = int(arg.split("$")[1])
                if target == "btnSave" and ev:
                    try:
                        cost = int(float(f.get("txtCost", "").replace(",", "").replace("$", "")))
                    except ValueError:
                        cost = -1
                    item = f.get("txtItem", "").strip()
                    if item and cost >= 0:
                        with lab.lock:
                            lab.lines.setdefault(ev, []).append({"item": item, "supplier": f.get("txtSupplier", "").strip(), "cost": cost})
                        return self._send(self._events(ev, saved=item))
                return self._send(self._events(ev))
            self._send(_page("Not found", "<div class='page'>The page cannot be found.</div>"), status=404)

        # pages -------------------------------------------------------------------------------------------

        def _login_page(self, err: str) -> bytes:
            msg = "<div class='err'>Invalid user name or password.</div>" if err else ""
            return _page("Event Budget Desk - Log In", f"""
<div class='box'><h2>Event Budget Desk</h2><p class='note'>Please log in to continue.</p>{msg}
<form method='post' action='/Login.asp'>
<label for='txtUser'>User name</label><input type='text' id='txtUser' name='txtUser' autocomplete='username'>
<label for='txtPassword'>Password</label><input type='password' id='txtPassword' name='txtPassword' autocomplete='current-password'>
<input type='submit' class='btn' id='btnLogin' value='Log In'>
</form></div>""")

        def _phone(self) -> bytes:
            """A stand-in for the user's phone: the security codes the app sent, newest first."""
            msgs = "".join(
                f"<div class='sms'><div class='t'>{t}</div>{text.replace(lab.code, f'<b id=code>{lab.code}</b>') if lab.code and lab.code in text else text}</div>"
                for t, text in reversed(lab.sms)) or "<p class='note'>No messages</p>"
            return f"""<!DOCTYPE html><html><head><meta charset='utf-8'><title>Phone</title>
<meta http-equiv='refresh' content='2'><style>
body{{margin:0;background:#1d232b;font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif;display:grid;place-items:center;min-height:100vh}}
.phone{{width:300px;height:560px;background:#0b0d10;border-radius:36px;padding:14px;box-shadow:0 10px 40px #0008}}
.screen{{background:#f2f3f5;border-radius:26px;height:100%;overflow:hidden;display:flex;flex-direction:column}}
.bar{{background:#fff;padding:18px 16px 10px;font-weight:600;border-bottom:1px solid #ddd}}
.list{{flex:1;padding:12px;overflow:auto}}
.sms{{background:#e4e6eb;border-radius:16px;padding:10px 12px;margin:0 0 10px;font-size:14px;line-height:1.35}}
.sms b{{font-size:20px;letter-spacing:2px;color:#0b57d0}}
.t{{font-size:11px;color:#777;margin-bottom:2px}}
.foot{{background:#fff;border-top:1px solid #ddd;padding:10px 14px;font-size:13px}}
.foot b{{font-size:18px}} .note{{color:#777}}
</style></head><body><div class='phone'><div class='screen'>
<div class='bar'>Messages &middot; Event Budget Desk</div><div class='list'>{msgs}</div>
<div class='foot' id='counter'>Security codes sent: <b id='codes'>{lab.codes_asked}</b></div>
</div></div></body></html>""".encode()

        def _verify_page(self, err: str) -> bytes:
            msg = "<div class='err'>That code is not right. Check your phone and try again.</div>" if err else ""
            return _page("Event Budget Desk - Security Code", f"""
<div class='box'><h2>Security check</h2>
<p class='note'>We sent a 6 digit security code to your phone ending in 47.</p>{msg}
<form method='post' action='/Verify.asp'>
<label for='txtCode'>Security code</label><input type='text' id='txtCode' name='txtCode' maxlength='6' inputmode='numeric'>
<input type='submit' class='btn' id='btnVerify' value='Verify'>
</form></div>""")

        def _menu(self) -> bytes:
            def menu(key: str, title: str, links: list[tuple[str, str]], left: int) -> str:
                items = "".join(f"<a href='{h}' target='main'>{html.escape(t)}</a>" for t, h in links)
                return (f"<td class='mnu' onmouseover=\"showMenu('m{key}')\" onmouseout='hideMenu()'>{title}</td>"
                        f"<div class='drop' id='m{key}' style='left:{left}px' onmouseover='keep()' onmouseout='hideMenu()'>{items}</div>")
            cells = "".join([
                menu("Ev", "Events", [("Event list", "/Events.asp"), ("Spring Product Launch", "/Events.asp?ev=1"),
                                     ("Annual Partner Summit", "/Events.asp?ev=2")], 170),
                menu("Inv", "Invoices", [("Supplier invoices", "/Invoices.asp")], 250),
            ])
            return _page("Menu", f"""<div class='top'><span class='brand'>Event Budget Desk</span>
<table cellspacing='0'><tr>{cells}</tr></table>
<span style='margin-left:auto'><a href='/Logout.asp' target='_top' style='color:#fff'>Log Off</a></span></div>""", MENU_JS)

        def _home(self) -> bytes:
            rows = "".join(f"<tr><td>{html.escape(e['name'])}</td><td class='num'>{_money(e['budget'])}</td>"
                           f"<td class='num'>{_money(lab.spent(e['id']))}</td></tr>" for e in lab.events)
            return _page("Home", f"""<div class='page'><h2>Welcome back</h2>
<p class='note'>Use the menu above. Budgets at a glance:</p>
<table class='grid'><thead><tr><th>Event</th><th>Budget</th><th>Spent</th></tr></thead><tbody>{rows}</tbody></table></div>""")

        def _events(self, ev: int, saved: str = "") -> bytes:
            hidden = ("<input type='hidden' name='__EVENTTARGET'><input type='hidden' name='__EVENTARGUMENT'>"
                      "<input type='hidden' name='__VIEWSTATE' value='/wEPDwUKMTY3NzE5MjIzNmRk'>")
            if not ev:
                rows = "".join(
                    f"<tr><td><a href=\"javascript:__doPostBack('gvEvents','Select${e['id']}')\">{html.escape(e['name'])}</a></td>"
                    f"<td>{html.escape(e['client'])}</td><td>{e['date']}</td><td class='num'>{_money(e['budget'])}</td>"
                    f"<td class='num'>{_money(lab.spent(e['id']))}</td></tr>" for e in lab.events)
                return _page("Events", f"""<form name='aspnetForm' method='post' action='/Events.asp'>{hidden}
<div class='page'><h2>Events</h2><table class='grid'><thead><tr><th>Event</th><th>Client</th><th>Date</th><th>Budget</th><th>Spent</th></tr></thead>
<tbody>{rows}</tbody></table></div></form>""", POSTBACK_JS)
            e = next((x for x in lab.events if x["id"] == ev), None)
            if e is None:
                return _page("Events", "<div class='page'>No such event.</div>")
            rows = "".join(f"<tr><td>{html.escape(line['item'])}</td><td>{html.escape(line['supplier'])}</td>"
                           f"<td class='num'>{_money(line['cost'])}</td></tr>" for line in lab.lines.get(ev, []))
            left = e["budget"] - lab.spent(ev)
            msg = f"<p class='ok' role='status'>Budget line '{html.escape(saved)}' saved.</p>" if saved else ""
            check = ("function checkSave(){var c=document.getElementById('txtCost').value.replace(/[,$]/g,'');"
                     "if(!document.getElementById('txtItem').value||isNaN(parseFloat(c))){alert('Enter an item and a cost in dollars.');return false;}"
                     "if(!confirm('Save this budget line?'))return false;__doPostBack('btnSave','');return false;}")
            return _page(e["name"], f"""<form name='aspnetForm' method='post' action='/Events.asp'>{hidden}
<input type='hidden' name='ev' value='{ev}'><div class='page'><h2>{html.escape(e['name'])}</h2>
<p>Client: {html.escape(e['client'])} &nbsp; Date: {e['date']} &nbsp; Budget: {_money(e['budget'])} &nbsp;
Remaining: <b id='lblRemaining'>{_money(left)}</b></p>{msg}
<table class='grid'><thead><tr><th>Item</th><th>Supplier</th><th>Cost</th></tr></thead><tbody>{rows}</tbody></table>
<fieldset style='margin-top:12px;width:540px'><legend>Add budget line</legend>
<label for='txtItem'>Item</label> <input type='text' id='txtItem' name='txtItem'>
<label for='txtSupplier'>Supplier</label> <input type='text' id='txtSupplier' name='txtSupplier'>
<label for='txtCost'>Cost</label> <input type='text' id='txtCost' name='txtCost' size='8'>
<input type='button' class='btn' id='btnSave' value='Save line' onclick='return checkSave()'></fieldset>
<p><a href='/Events.asp'>Back to the event list</a></p></div></form>""", POSTBACK_JS + check)

        def _invoices(self) -> bytes:
            name = {e["id"]: e["name"] for e in lab.events}
            rows = "".join(
                f"<tr><td>{i['no']}</td><td>{html.escape(name[i['event']])}</td><td>{html.escape(i['supplier'])}</td>"
                f"<td class='num'>{_money(i['amount'])}</td><td>{i['status']}</td>"
                f"<td><a href='#' onclick=\"window.open('/InvoicePreview.asp?no={i['no']}','preview','width=640,height=460');return false;\">Preview</a></td></tr>"
                for i in lab.invoices)
            return _page("Invoices", f"""<div class='page'><h2>Supplier invoices</h2>
<table class='grid'><thead><tr><th>Invoice</th><th>Event</th><th>Supplier</th><th>Amount</th><th>Status</th><th></th></tr></thead>
<tbody>{rows}</tbody></table></div>""")

        def _invoice_preview(self, no: str) -> bytes:
            inv = next((i for i in lab.invoices if i["no"] == no), None)
            if inv is None:
                return _page("Invoice", "<div class='page'>No such invoice.</div>")
            ev = next(e for e in lab.events if e["id"] == inv["event"])
            return _page(f"Invoice {no}", f"""<div class='page'><h2>Invoice {no}</h2>
<table class='grid'><tbody><tr><th>Supplier</th><td>{html.escape(inv['supplier'])}</td></tr>
<tr><th>Event</th><td>{html.escape(ev['name'])}</td></tr><tr><th>Amount</th><td>{_money(inv['amount'])}</td></tr>
<tr><th>Status</th><td>{inv['status']}</td></tr></tbody></table>
<input type='button' class='btn' value='Close' onclick='window.close()'></div>""")

    return Handler


def serve(port: int = 8094) -> tuple[ThreadingHTTPServer, Lab]:
    lab = Lab()
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(lab))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, lab


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8094)
    args = ap.parse_args()
    srv, _ = serve(args.port)
    print(f"Event Budget Desk on http://127.0.0.1:{srv.server_address[1]}/  (user {USER}, password {PASSWORD}; "
          f"the 2FA code is shown on /_phone)")
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        srv.shutdown()


if __name__ == "__main__":
    main()
