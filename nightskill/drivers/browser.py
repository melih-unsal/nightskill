"""BrowserDriver: Playwright for web apps, reading the DOM, not only an accessibility view.

The browser runs headed inside the sandbox display, so the control room shows
it like any other window. A small in-page script computes role, accessible
name, state and bounding box for every interactive or text element, and adds
what only HTML knows:

- a stable unique selector (data-testid and friends, a non generated #id, name)
- the link target (href, and whether it leaves the app's origin)
- the row, list item or form the element sits in ("Delete" in row "Buy milk")
- placeholder, input type, required, aria-expanded, the options of a select
- the page URL, which is part of the screen identity (routes, #/filters)

Actions find their element by that stable selector first, then by ARIA role
and name (Playwright's get_by_role), then by the id of the last snapshot. So
generated tools keep working when the page re-renders. Links that leave the
app are never followed, and `navigate` only opens pages of the same site.
"""

from __future__ import annotations

from typing import Any

from nightskill.drivers.atspi import take_screenshot_png
from nightskill.drivers.base import Action, ActionResult, Element, Snapshot, UIDriver, resolve_selector

SNAPSHOT_JS = r"""
() => {
  const ROLE_BY_TAG = {A:'link', BUTTON:'button', SELECT:'combobox', TEXTAREA:'textbox', LI:'listitem',
    H1:'heading', H2:'heading', H3:'heading', H4:'heading', LABEL:'label', P:'paragraph', SUMMARY:'button', OPTION:'option'};
  const inputRole = (el) => {
    const t = (el.getAttribute('type') || 'text').toLowerCase();
    if (t === 'checkbox') return 'checkbox';
    if (t === 'radio') return 'radio';
    if (['button','submit','reset'].includes(t)) return 'button';
    if (t === 'hidden') return null;
    return 'textbox';
  };
  const textOf = (el) => (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim();
  const nameOf = (el) => {
    const aria = el.getAttribute('aria-label'); if (aria) return aria.trim();
    const lb = el.getAttribute('aria-labelledby');
    if (lb) { const n = lb.split(/\s+/).map(id => document.getElementById(id)).filter(Boolean).map(textOf).join(' '); if (n) return n; }
    if (el.id) { const l = document.querySelector(`label[for="${CSS.escape(el.id)}"]`); if (l) return textOf(l); }
    if (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') return (el.getAttribute('placeholder') || el.getAttribute('title') || el.getAttribute('name') || '').trim();
    const t = textOf(el); if (t) return t.slice(0, 80);
    return (el.getAttribute('title') || el.getAttribute('alt') || '').trim();
  };
  const visible = (el) => {
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return false;
    const s = getComputedStyle(el);
    if (s.visibility === 'hidden' || s.display === 'none' || parseFloat(s.opacity) === 0) return false;
    return r.bottom > 0 && r.right > 0 && r.top < innerHeight && r.left < innerWidth;
  };
  const pathOf = (el) => {
    const parts = [];
    while (el && el.nodeType === 1 && el !== document.body) {
      let i = 0, sib = el; while ((sib = sib.previousElementSibling)) i++;
      parts.unshift(el.tagName.toLowerCase() + i); el = el.parentElement;
    }
    return parts.join('/');
  };
  const unique = (sel) => { try { return document.querySelectorAll(sel).length === 1; } catch (e) { return false; } };
  const stableSelector = (el) => {
    const tag = el.tagName.toLowerCase();
    for (const a of ['data-testid', 'data-test', 'data-cy', 'data-qa']) {
      const v = el.getAttribute(a); if (v && unique(`[${a}="${CSS.escape(v)}"]`)) return `[${a}="${CSS.escape(v)}"]`;
    }
    // Generated ids (react-select-3, ember123, uuids, React's useId ":r5:", "«r5»", "_r_5_") change between page loads: skip them.
    if (el.id && !/\d{3,}|[0-9a-f]{8}-|^:|«|_r_[0-9a-z]*_|^(ember|react|mui|radix|headlessui|base-ui)/i.test(el.id) && unique('#' + CSS.escape(el.id))) return '#' + CSS.escape(el.id);
    const nm = el.getAttribute('name'); if (nm && unique(`${tag}[name="${CSS.escape(nm)}"]`)) return `${tag}[name="${CSS.escape(nm)}"]`;
    // aria-label is left out on purpose: it usually holds data ("Delete Buy milk"), and the
    // ARIA role + name lookup already finds such controls.
    return '';
  };
  const contextOf = (el) => {
    const row = el.closest('li, tr, [role=row], [role=listitem], article');
    if (row && row !== el) { const t = textOf(row); if (t) return t.slice(0, 60); }
    const form = el.closest('form, fieldset, [role=dialog], dialog');
    if (form && form !== el) {
      const lg = form.querySelector('legend, h1, h2, h3, [role=heading]');
      return (form.getAttribute('aria-label') || (lg && textOf(lg)) || form.id || '').slice(0, 60);
    }
    return '';
  };
  const hintsOf = (el, role) => {
    const h = {};
    const css = stableSelector(el); if (css) h.css = css;
    if (el.tagName === 'A' && el.getAttribute('href')) {
      const raw = el.getAttribute('href');
      try {
        const u = new URL(el.href, location.href);
        if (u.origin !== location.origin) { h.href = u.href.slice(0, 120); h.external = '1'; }
        else h.href = (u.pathname + u.search + u.hash).slice(0, 120);
      } catch (e) { h.href = raw.slice(0, 120); }
      if (el.getAttribute('target') === '_blank') h.external = '1';
    }
    const ph = el.getAttribute('placeholder'); if (ph) h.placeholder = ph.slice(0, 60);
    if (el.tagName === 'INPUT') { const t = (el.getAttribute('type') || 'text').toLowerCase(); if (!['text','checkbox','radio','button','submit'].includes(t)) h.type = t; }
    if (el.required || el.getAttribute('aria-required') === 'true') h.required = '1';
    const ex = el.getAttribute('aria-expanded'); if (ex) h.expanded = ex;
    if (el.tagName === 'SELECT') h.options = Array.from(el.options).slice(0, 12).map(o => textOf(o)).join(' | ');
    const ctx = contextOf(el); if (ctx && ctx !== nameOf(el)) h.context = ctx;
    return h;
  };
  // A modal, a popover or a banner on top hides what is under it: those elements are on the page,
  // but a click lands on the overlay. Only what the topmost element at its center belongs to counts.
  const covered = (el) => {
    const r = el.getBoundingClientRect();
    const x = Math.min(Math.max(r.left + r.width / 2, 1), innerWidth - 1);
    const y = Math.min(Math.max(r.top + r.height / 2, 1), innerHeight - 1);
    const hit = document.elementFromPoint(x, y);
    return !!hit && hit !== el && !el.contains(hit) && !hit.contains(el);
  };
  const offX = window.screenX + Math.max(0, (outerWidth - innerWidth) / 2);
  const offY = window.screenY + Math.max(0, outerHeight - innerHeight);
  const out = []; const texts = [];
  let n = 0;
  document.querySelectorAll('[data-ns-id]').forEach(e => e.removeAttribute('data-ns-id'));
  const all = document.body ? document.body.querySelectorAll('*') : [];
  for (const el of all) {
    if (!visible(el)) continue;
    let role = el.getAttribute('role') || (el.tagName === 'INPUT' ? inputRole(el) : ROLE_BY_TAG[el.tagName]);
    const clickable = el.onclick || el.getAttribute('onclick') || (el.tagName === 'DIV' && getComputedStyle(el).cursor === 'pointer');
    if (!role && clickable) role = 'button';
    if (!role) continue;
    const interactive = ['link','button','combobox','textbox','checkbox','radio','tab','menuitem','option','switch'].includes(role) || (role === 'listitem' && false);
    const name = nameOf(el);
    if (covered(el)) continue;
    if (!interactive) {
      if (['heading','label','paragraph','listitem'].includes(role)) { const t = textOf(el); if (t && t.length < 200 && !texts.includes(t)) texts.push(t); }
      if (role !== 'listitem') continue;
      // List items are reported as elements too: double click often edits them.
    }
    const r = el.getBoundingClientRect();
    const states = [];
    if (el.checked) states.push('checked');
    if (el.disabled) states.push('insensitive');
    if (document.activeElement === el) states.push('focused');
    if (role === 'textbox') states.push('editable');
    let actions = ['click'];
    if (role === 'textbox') actions = ['type', 'click'];
    if (role === 'combobox') actions = ['click', 'select'];
    if (role === 'listitem') actions = ['double_click'];
    n += 1; const id = 'e' + n; el.setAttribute('data-ns-id', id);
    out.push({id, role, name: name.slice(0, 120), value: (typeof el.value === 'string' && !['checkbox', 'radio'].includes(role)) ? el.value : null,
      states, actions, path: pathOf(el), attrs: hintsOf(el, role),
      bbox: [Math.round(r.left + offX), Math.round(r.top + offY), Math.round(r.width), Math.round(r.height)]});
  }
  return {title: document.title, url: location.href, elements: out, texts: texts.slice(0, 40)};
}
"""


ARIA_ROLES = {"button", "link", "textbox", "checkbox", "radio", "combobox", "tab", "menuitem", "option", "switch", "listitem"}


def _short_error(exc: Exception) -> str:
    """The first line and the end of Playwright's call log: the end says why ("<div class=modal>
    intercepts pointer events"), which is what the explorer needs to recover."""
    lines = [ln.strip() for ln in str(exc).splitlines() if ln.strip()]
    if not lines:
        return type(exc).__name__
    head, tail = lines[0][:160], " | ".join(lines[1:])[-260:]
    return f"{type(exc).__name__}: {head}" + (f" ... {tail}" if tail else "")


class BrowserDriver(UIDriver):
    name = "browser"

    def __init__(self, screen: tuple[int, int] = (1280, 800)) -> None:
        self.screen = screen
        self.app: dict[str, Any] = {}
        self._pw = None
        self._browser = None
        self._context = None
        self.page = None
        self._last: list[Element] = []

    async def launch(self, app: dict[str, Any]) -> None:
        from playwright.async_api import async_playwright

        self.app = app
        if self._pw is None:
            self._pw = await async_playwright().start()
        if self._browser is None:
            w, h = self.screen
            self._browser = await self._pw.chromium.launch(
                headless=False,
                args=[f"--window-size={w},{h}", "--window-position=0,0", "--no-first-run", "--disable-infobars", "--test-type"],
            )
        await self._new_page()

    async def _new_page(self) -> None:
        if self._context is not None:
            await self._context.close()
        self._context = await self._browser.new_context(no_viewport=True)
        self.page = await self._context.new_page()
        self._last = []  # element ids belong to the page that was snapshotted
        await self.page.goto(self.app["url"], wait_until="domcontentloaded")
        await self.page.wait_for_timeout(500)

    async def reset(self, hard: bool = False) -> None:
        if hard and self._browser is not None:
            await self._browser.close()
            self._browser = None
            await self.launch(self.app)
            return
        await self._new_page()  # a fresh context clears cookies and localStorage

    async def close(self) -> None:
        if self._browser is not None:
            await self._browser.close()
        if self._pw is not None:
            await self._pw.stop()

    async def snapshot(self) -> Snapshot:
        snap = Snapshot(app=self.app.get("name", ""), driver=self.name, screen=self.screen, platform="web")
        if self.page is None:
            snap.error = "browser not launched"
            return snap
        try:
            data = await self.page.evaluate(SNAPSHOT_JS)
        except Exception as exc:  # noqa: BLE001
            snap.error = f"snapshot failed: {exc}"
            return snap
        snap.window_title = data.get("title") or data.get("url", "")
        snap.url = data.get("url", "")
        snap.windows = [snap.window_title]
        snap.elements = [Element(window=snap.window_title, **e) for e in data["elements"]]
        snap.texts = data.get("texts", [])
        self._last = snap.elements
        return snap

    async def _locator(self, action: Action) -> tuple[Any, Element | None]:
        """Stable selector, then ARIA role + name, then the id of the last snapshot."""
        page = self.page
        sel = action.selector or {}
        if not self._last:
            await self.snapshot()
        css = sel.get("css")
        if css:
            loc = page.locator(css)
            if await loc.count() == 1:
                return loc, next((e for e in self._last if e.attrs.get("css") == css), None)
        el = await self._resolve(action)
        if el is not None:
            loc = page.locator(f'[data-ns-id="{el.id}"]')
            if await loc.count() == 0:  # the page re-rendered since the snapshot: tag the elements again
                await self.snapshot()
                el = await self._resolve(action)
                loc = page.locator(f'[data-ns-id="{el.id}"]') if el is not None else None
            if loc is not None and el is not None:
                return loc, el
        role, name = sel.get("role"), sel.get("name")
        if role in ARIA_ROLES and name:
            loc = page.get_by_role(role, name=name, exact=True)
            if await loc.count() == 1:
                return loc, None
        return None, None

    async def _resolve(self, action: Action) -> Element | None:
        el = resolve_selector(self._last, action.selector or {}) if action.selector else None
        if el is None and action.element_id:
            el = next((e for e in self._last if e.id == action.element_id), None)
        if el is None and action.selector:
            await self.snapshot()
            el = resolve_selector(self._last, action.selector)
        return el

    async def act(self, action: Action) -> ActionResult:
        page = self.page
        try:
            if action.kind == "key":
                for combo in (action.keys or "").split():
                    await page.keyboard.press(_pw_key(combo))
                await page.wait_for_timeout(250)
                return ActionResult(ok=True)
            if action.kind == "click_xy":
                await page.mouse.click(*self._to_viewport(action.x or 0, action.y or 0))
                return ActionResult(ok=True, point=(action.x or 0, action.y or 0))
            if action.kind == "type" and not action.selector and not action.element_id and action.x is not None:
                await page.mouse.click(*self._to_viewport(action.x, action.y or 0))
                await page.keyboard.type(action.text or "", delay=25)
                return ActionResult(ok=True, point=(action.x, action.y or 0))
            if action.kind == "wait":
                await page.wait_for_timeout(min(float(action.text or 1), 5) * 1000)
                return ActionResult(ok=True)
            if action.kind == "scroll":
                await page.mouse.wheel(0, 120 * (action.delta or 3))
                return ActionResult(ok=True)
            if action.kind == "navigate":
                return await self._navigate(action.text or "")
            loc, el = await self._locator(action)
            if loc is None:
                return ActionResult(ok=False, error="element not found in the current page")
            if el is not None and el.attrs.get("external") and action.kind in ("click", "double_click") \
                    and not self.app.get("allow_external_links"):
                return ActionResult(ok=False, error=f"link leaves the app ({el.attrs.get('href')}): not followed", target=el)
            if action.kind == "click" or action.kind == "focus":
                await loc.click(timeout=4000)
            elif action.kind == "double_click":
                await loc.dblclick(timeout=4000)
            elif action.kind == "type":
                await loc.click(timeout=4000)
                if action.clear:
                    try:
                        await loc.fill("", timeout=2000)
                    except Exception:  # noqa: BLE001
                        # A code editor or a custom widget (role=textbox on a div) cannot be filled: clear it the way a person would.
                        await page.keyboard.press("Control+A")
                        await page.keyboard.press("Backspace")
                await page.keyboard.type(action.text or "", delay=25)
            elif action.kind == "select":
                await loc.select_option(label=action.text, timeout=4000)
            await page.wait_for_timeout(300)
            return ActionResult(ok=True, target=el, point=el.center if el is not None else None)
        except Exception as exc:  # noqa: BLE001
            return ActionResult(ok=False, error=_short_error(exc))

    async def _navigate(self, target: str) -> ActionResult:
        """Open a page of the same site (a link's href, a route). Other origins are refused."""
        from urllib.parse import urljoin, urlparse

        base = self.page.url or self.app["url"]
        url = urljoin(base, target.strip())
        if urlparse(url).netloc != urlparse(self.app["url"]).netloc:
            return ActionResult(ok=False, error=f"{url} is not part of the app ({self.app['url']})")
        await self.page.goto(url, wait_until="domcontentloaded")
        await self.page.wait_for_timeout(400)
        self._last = []
        return ActionResult(ok=True)

    def _to_viewport(self, x: int, y: int) -> tuple[int, int]:
        # Screen to viewport: the inverse of the offset used in SNAPSHOT_JS. Approximate
        # (browser chrome height), only used for vision clicks.
        return x, max(0, y - 80)

    async def screenshot(self) -> bytes:
        # Full screen grab so the screenshot matches what the control room shows.
        import asyncio

        return await asyncio.to_thread(take_screenshot_png)


def _pw_key(xdo: str) -> str:
    """xdotool key syntax (ctrl+s, Return) to Playwright (Control+s, Enter)."""
    mapping = {"ctrl": "Control", "alt": "Alt", "shift": "Shift", "super": "Meta", "return": "Enter", "esc": "Escape"}
    parts = [mapping.get(p.lower(), p) for p in xdo.split("+")]
    return "+".join(parts)
