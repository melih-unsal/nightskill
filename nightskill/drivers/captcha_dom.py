"""CAPTCHAs on a web page, seen from the browser: where they are, their pictures, and the answer typed in.

This is the browser half of the CAPTCHA solver (the model half is agents/captcha.py). It runs next to the
browser (in the slot daemon, or in this process in lite mode), through `BrowserDriver.page_op`, so the
solver works the same with a local browser and with a remote sandbox:

* `captcha_find`: every CAPTCHA on the page and in its frames, read from the DOM, no model call.
    - text: a distorted text picture and the field its answer goes in ("Enter the code you see");
    - recaptcha_checkbox, hcaptcha_checkbox, turnstile: an "I am not a robot" box;
    - recaptcha_grid: the "select all images with ..." puzzle, with its instruction, tiles and button;
    - image_challenge: another visible puzzle frame (hCaptcha, Arkose): its picture goes to the model as a whole.
* `captcha_image`: the picture of one CAPTCHA, as PNG (the element itself, not a downscaled screenshot).
* `captcha_answer`: types an answer into the field of a text CAPTCHA, and submits it when the form holds
  nothing else to fill in.

Every box is in viewport pixels: the coordinates of `page_op("click_point")`.
"""

from __future__ import annotations

import base64
import re
from typing import Any

# A text CAPTCHA: a picture (img or canvas) and a text field, one of them named like a CAPTCHA, close together.
TEXT_FIND_JS = r"""
() => {
  const RX = /captcha|securimage|kaptcha|verif(y|ication)[-_ ]?(code|image)|security[-_ ]?(code|image)|code[-_ ]?image/i;
  const attrs = (el) => [el.id, typeof el.className === 'string' ? el.className : '', el.getAttribute('name'),
    el.getAttribute('src'), el.getAttribute('alt'), el.getAttribute('title'), el.getAttribute('placeholder'),
    el.getAttribute('aria-label')].filter(Boolean).join(' ');
  const visible = (el, minW, minH) => {
    const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
    return r.width >= minW && r.height >= minH && s.visibility !== 'hidden' && s.display !== 'none' && parseFloat(s.opacity) > 0;
  };
  const named = (el) => RX.test(attrs(el)) || !!(el.parentElement && el.parentElement.closest('[id*=captcha i],[class*=captcha i]'));
  const pathOf = (el) => {
    if (el.id && document.querySelectorAll('#' + CSS.escape(el.id)).length === 1) return '#' + CSS.escape(el.id);
    const parts = [];
    for (let n = el; n && n.nodeType === 1 && n !== document.documentElement; n = n.parentElement) {
      let i = 1, s = n; while ((s = s.previousElementSibling)) if (s.tagName === n.tagName) i++;
      parts.unshift(n.tagName.toLowerCase() + ':nth-of-type(' + i + ')');
    }
    return parts.join(' > ');
  };
  const center = (el) => { const r = el.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; };
  const dist = (a, b) => { const p = center(a), q = center(b); return Math.hypot(p[0] - q[0], p[1] - q[1]); };
  const pictures = [...document.querySelectorAll('img, canvas')].filter((e) => visible(e, 30, 15));
  const fields = [...document.querySelectorAll('input:not([type]), input[type=text], input[type=search], input[type=tel], input[type=number]')]
    .filter((e) => visible(e, 20, 8) && !e.disabled && !e.readOnly);
  const out = []; const usedPic = new Set(); const usedField = new Set();
  const pair = (pic, field) => {
    usedPic.add(pic); usedField.add(field);
    const form = field.form;
    const submit = form && form.querySelector('button[type=submit], input[type=submit], button:not([type])');
    // Submit only a form that holds nothing else to fill in: a CAPTCHA gate, not a login form half filled.
    const others = form ? [...form.querySelectorAll('input, textarea')].filter((e) => e !== field && visible(e, 5, 5) &&
      !['hidden', 'submit', 'button', 'checkbox', 'radio', 'image', 'reset'].includes((e.type || '').toLowerCase()) && !e.value) : [];
    out.push({image: pathOf(pic), input: pathOf(field), submit: submit ? pathOf(submit) : null,
              submit_ok: !!submit && others.length === 0, label: (field.getAttribute('placeholder') || field.getAttribute('aria-label') || field.name || '').slice(0, 60)});
  };
  const nearest = (el, list, used) => {
    let best = null, bd = 400;
    for (const c of list) { if (used.has(c)) continue; const d = dist(el, c); if (d < bd) { bd = d; best = c; } }
    return best;
  };
  for (const pic of pictures) {
    if (!named(pic)) continue;
    const named_fields = fields.filter((f) => named(f));
    const f = nearest(pic, named_fields, usedField) || nearest(pic, fields, usedField);
    if (f) pair(pic, f);
  }
  for (const f of fields) {
    if (usedField.has(f) || !named(f)) continue;
    const pic = nearest(f, pictures, usedPic);
    if (pic) pair(pic, f);
  }
  return out;
}
"""

GRID_JS = r"""
() => {
  const q = (s) => document.querySelector(s);
  const desc = q('.rc-imageselect-desc-wrapper') || q('.rc-imageselect-desc') || q('.rc-imageselect-desc-no-canonical');
  const err = [...document.querySelectorAll('.rc-imageselect-error-select-more, .rc-imageselect-error-dynamic-more, .rc-imageselect-incorrect-response')]
    .filter((e) => getComputedStyle(e).display !== 'none').map((e) => e.innerText.trim()).filter(Boolean);
  return {prompt: desc ? desc.innerText.replace(/\s+/g, ' ').trim() : '', errors: err,
          tiles: document.querySelectorAll('td.rc-imageselect-tile').length};
}
"""

RECAPTCHA_ANCHOR = re.compile(r"recaptcha/(api2|enterprise)/anchor")
RECAPTCHA_BFRAME = re.compile(r"recaptcha/(api2|enterprise)/bframe")
HCAPTCHA = re.compile(r"hcaptcha\.com/.*(#|&|\?)frame=(checkbox|challenge)|newassets\.hcaptcha\.com")
TURNSTILE = re.compile(r"challenges\.cloudflare\.com/.+turnstile|/cdn-cgi/challenge-platform/")
OTHER_CHALLENGE = re.compile(r"arkoselabs\.com|funcaptcha|geo\.captcha-delivery\.com", re.I)


def _box(b: dict[str, float] | None) -> list[int] | None:
    return [int(b["x"]), int(b["y"]), int(b["width"]), int(b["height"])] if b else None


async def _frame_box(frame: Any) -> list[int] | None:
    """The frame's box in the viewport, or None when it is not shown."""
    try:
        el = await frame.frame_element()
        if not await el.is_visible():
            return None
        box = _box(await el.bounding_box())
    except Exception:  # noqa: BLE001 - a frame that went away
        return None
    if not box or box[2] < 20 or box[3] < 20:
        return None
    return box


async def _locator_box(loc: Any) -> list[int] | None:
    try:
        if await loc.count() == 0:
            return None
        return _box(await loc.first.bounding_box(timeout=1500))
    except Exception:  # noqa: BLE001
        return None


async def find(drv: Any) -> list[dict[str, Any]]:
    """Every CAPTCHA on the page. Keeps the frames and selectors in `drv._captchas` for the other operations."""
    page = drv.page
    found: list[dict[str, Any]] = []
    handles: dict[str, dict[str, Any]] = {}

    def add(info: dict[str, Any], handle: dict[str, Any]) -> None:
        cid = f"c{len(found) + 1}"
        info["id"] = cid
        found.append(info)
        handles[cid] = handle

    for frame in page.frames:
        url = frame.url or ""
        if RECAPTCHA_ANCHOR.search(url):
            if "size=invisible" in url:
                continue  # the "protected by reCAPTCHA" badge: no box; its puzzle opens when the site asks for it
            fbox = await _frame_box(frame)
            if fbox:
                box = await _locator_box(frame.locator("#recaptcha-anchor")) or [fbox[0] + 12, fbox[1] + fbox[3] // 2 - 14, 28, 28]
                checked = False
                try:
                    checked = (await frame.locator("#recaptcha-anchor").get_attribute("aria-checked", timeout=1000)) == "true"
                except Exception:  # noqa: BLE001
                    pass
                add({"kind": "recaptcha_checkbox", "box": box, "frame_box": fbox, "checked": checked}, {"frame": frame})
            continue
        if RECAPTCHA_BFRAME.search(url):
            fbox = await _frame_box(frame)
            if fbox and fbox[2] > 200 and fbox[3] > 200:
                try:
                    meta = await frame.evaluate(GRID_JS)
                except Exception:  # noqa: BLE001
                    meta = {"prompt": "", "errors": [], "tiles": 0}
                tiles = []
                for i in range(int(meta.get("tiles") or 0)):
                    b = await _locator_box(frame.locator("td.rc-imageselect-tile").nth(i))
                    if b:
                        tiles.append(b)
                verify = await _locator_box(frame.locator("#recaptcha-verify-button"))
                add({"kind": "recaptcha_grid", "box": fbox, "prompt": meta.get("prompt", ""), "errors": meta.get("errors", []),
                     "tiles": tiles, "verify": verify}, {"frame": frame})
            continue
        if HCAPTCHA.search(url):
            fbox = await _frame_box(frame)
            if not fbox:
                continue
            if "frame=checkbox" in url:
                box = await _locator_box(frame.locator("#checkbox")) or [fbox[0] + 16, fbox[1] + fbox[3] // 2 - 14, 28, 28]
                checked = False
                try:
                    checked = (await frame.locator("#checkbox").get_attribute("aria-checked", timeout=1000)) == "true"
                except Exception:  # noqa: BLE001
                    pass
                add({"kind": "hcaptcha_checkbox", "box": box, "frame_box": fbox, "checked": checked}, {"frame": frame})
            elif fbox[2] > 200 and fbox[3] > 200:
                add({"kind": "image_challenge", "box": fbox, "vendor": "hcaptcha"}, {"frame": frame})
            continue
        if TURNSTILE.search(url):
            fbox = await _frame_box(frame)
            if fbox:
                # The box is in a closed shadow root: a person sees it at the left of the widget.
                add({"kind": "turnstile", "box": [fbox[0] + 16, fbox[1] + fbox[3] // 2 - 12, 24, 24], "frame_box": fbox,
                     "checked": False}, {"frame": frame})
            continue
        if OTHER_CHALLENGE.search(url):
            fbox = await _frame_box(frame)
            if fbox and fbox[2] > 200 and fbox[3] > 150:
                add({"kind": "image_challenge", "box": fbox, "vendor": "other"}, {"frame": frame})
            continue
        try:
            texts = await frame.evaluate(TEXT_FIND_JS)
        except Exception:  # noqa: BLE001 - a frame that is navigating or cross-origin without access
            continue
        if frame is not page.main_frame and await _frame_box(frame) is None:
            continue
        for t in texts:
            img_box = await _locator_box(frame.locator(t["image"]))
            in_box = await _locator_box(frame.locator(t["input"]))
            if not img_box or not in_box:
                continue
            add({"kind": "text", "box": img_box, "input_box": in_box, "label": t.get("label", ""), "field": t["input"],
                 "submit": bool(t.get("submit")), "submit_ok": bool(t.get("submit_ok"))},
                {"frame": frame, "image": t["image"], "input": t["input"], "submit": t.get("submit")})
    drv._captchas = handles
    return found


async def image(drv: Any, cid: str) -> bytes:
    h = (getattr(drv, "_captchas", None) or {}).get(cid)
    if h is None:
        raise KeyError(f"no CAPTCHA {cid!r}: call captcha_find first")
    frame = h["frame"]
    if "image" in h:
        loc = frame.locator(h["image"]).first
        await loc.scroll_into_view_if_needed(timeout=4000)
        box = await loc.bounding_box(timeout=4000)
    else:
        box = await (await frame.frame_element()).bounding_box()
    if not box:
        raise RuntimeError(f"CAPTCHA {cid!r} is not on the screen")
    # A clip of the viewport, not an element screenshot: that one resizes the page for a moment, which a
    # person watching (or a recording) sees as a flash.
    size = drv.page.viewport_size or await drv.page.evaluate("() => ({width: innerWidth, height: innerHeight})")
    vw, vh = size["width"], size["height"]
    x, y = max(box["x"], 0), max(box["y"], 0)
    w, hgt = min(box["width"], vw - x), min(box["height"], vh - y)
    return await drv.page.screenshot(type="png", clip={"x": x, "y": y, "width": w, "height": hgt})


async def _click(drv: Any, loc: Any) -> None:
    """The driver's own click: a person's mouse on a CAPTCHA (unless it is switched off), or a plain one."""
    click = getattr(drv, "_click_locator", None)
    await (click(loc, force=True) if click else loc.click(timeout=4000))


async def answer(drv: Any, cid: str, text: str, submit: bool) -> dict[str, Any]:
    h = (getattr(drv, "_captchas", None) or {}).get(cid)
    if h is None or "input" not in h:
        return {"ok": False, "error": f"no text CAPTCHA {cid!r}"}
    frame, page = h["frame"], drv.page
    field = frame.locator(h["input"]).first
    await _click(drv, field)
    try:
        await field.fill("", timeout=2000)
    except Exception:  # noqa: BLE001
        await page.keyboard.press("Control+A")
        await page.keyboard.press("Backspace")
    await page.keyboard.type(text, delay=60)
    submitted = False
    if submit and h.get("submit"):
        await page.wait_for_timeout(300)
        before = await _picture_key(frame, h["image"])
        await _click(drv, frame.locator(h["submit"]).first)
        submitted = True
        # The answer was sent: wait until the page leaves or shows a new picture, or the next look would still
        # see the old CAPTCHA and take a right answer for a wrong one.
        for _ in range(25):
            await page.wait_for_timeout(200)
            try:
                if await _picture_key(frame, h["image"]) != before:
                    break
            except Exception:  # noqa: BLE001 - the frame navigated away: the page changed
                break
    await drv.settle()
    return {"ok": True, "submitted": submitted}


async def _picture_key(frame: Any, selector: str) -> str:
    """What identifies the CAPTCHA picture shown now (its address, or a canvas's pixels), or "" when it is gone."""
    return await frame.evaluate("""(sel) => { const e = document.querySelector(sel); if (!e) return '';
        if (e.tagName === 'CANVAS') { try { return e.toDataURL().slice(-64); } catch (x) { return 'canvas'; } }
        return e.currentSrc || e.src || ''; }""", selector) + "|" + frame.url


async def page_op(drv: Any, op: str, **kw: Any) -> dict[str, Any]:
    if op == "captcha_find":
        return {"ok": True, "captchas": await find(drv)}
    if op == "captcha_image":
        try:
            png = await image(drv, str(kw.get("id") or ""))
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": str(exc)[:200]}
        return {"ok": True, "png_b64": base64.b64encode(png).decode()}
    if op == "captcha_answer":
        try:
            return await answer(drv, str(kw.get("id") or ""), str(kw.get("text") or ""), bool(kw.get("submit")))
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": str(exc)[:200]}
    return {"ok": False, "error": f"unknown CAPTCHA operation {op!r}"}
