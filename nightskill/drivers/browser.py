"""BrowserDriver: Playwright for web apps, using an accessibility snapshot of the DOM.

The browser runs headed inside the sandbox display, so the control room shows
it like any other window. A small in-page script computes role, accessible
name, state and bounding box for every interactive or text element and tags
each one with `data-ns-id`, so actions target elements, not pixels.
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
    out.push({id, role, name: name.slice(0, 120), value: (el.value !== undefined && typeof el.value === 'string') ? el.value : null,
      states, actions, path: pathOf(el), bbox: [Math.round(r.left + offX), Math.round(r.top + offY), Math.round(r.width), Math.round(r.height)]});
  }
  return {title: document.title, url: location.href, elements: out, texts: texts.slice(0, 40)};
}
"""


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
        snap.windows = [snap.window_title]
        snap.elements = [Element(window=snap.window_title, **e) for e in data["elements"]]
        snap.texts = data.get("texts", [])
        self._last = snap.elements
        return snap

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
            el = await self._resolve(action)
            if el is None:
                return ActionResult(ok=False, error="element not found in the current page")
            loc = page.locator(f'[data-ns-id="{el.id}"]')
            if action.kind == "click" or action.kind == "focus":
                await loc.click(timeout=4000)
            elif action.kind == "double_click":
                await loc.dblclick(timeout=4000)
            elif action.kind == "type":
                if action.clear:
                    await loc.fill("", timeout=4000)
                await loc.click(timeout=4000)
                await page.keyboard.type(action.text or "", delay=25)
            elif action.kind == "select":
                await loc.select_option(label=action.text, timeout=4000)
            await page.wait_for_timeout(300)
            return ActionResult(ok=True, target=el, point=el.center)
        except Exception as exc:  # noqa: BLE001
            return ActionResult(ok=False, error=f"{type(exc).__name__}: {str(exc)[:300]}")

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
