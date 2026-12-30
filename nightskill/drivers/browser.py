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

import asyncio
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from nightskill.drivers import in_the_way
from nightskill.drivers.atspi import take_screenshot_png
from nightskill.drivers.base import (
    Action,
    ActionResult,
    Element,
    Snapshot,
    UIDriver,
    account_refusal,
    drag_points,
    resolve_selector,
)

TRAFFIC_KEPT = 40  # data requests of the page kept while a run looks for the one behind a list
FETCH_MAX = 5_000_000  # bytes of an answer
# Settling after an action: a single page app draws the next page only after its data request returns,
# so a fixed pause read the old page and the effect of a click was credited to the next action.
FIND_WAIT_S = 3.0  # how long an action waits for its element to appear
SETTLE_QUIET_MS = 300  # the DOM has not changed for this long
SETTLE_MAX_S = 4.0  # never wait longer than this
SETTLE_IGNORE_REQUEST_S = 2.5  # a request still open after this long is a long poll or a stream: do not wait for it
LOADING_MAX_S = 12.0  # how long a page that says it is loading is waited for
# The sign on the page that says its answer is still on the way ("" without one): a region marked busy, a progress bar
# with no value, a "Loading..." or an animated spinner. The page around it does not change, so it looks done.
LOADING_JS = r"""
(() => {
  const says = /^\W*(loading|please wait|searching|calculating|processing|y\u00fckleniyor|laden|wird geladen|chargement|cargando|caricamento|carregando)\W*$/i;
  const seen = (e) => { const r = e.getBoundingClientRect();
    return r.width > 1 && r.height > 1 && r.bottom > 0 && r.right > 0 && r.top < innerHeight && r.left < innerWidth
      && (!e.checkVisibility || e.checkVisibility({checkOpacity: true, checkVisibilityCSS: true})); };
  const signs = '[aria-busy="true"], [role="status"], [role="alert"], [role="progressbar"], [class*="spinner" i], [class*="loader" i], [class*="loading" i]';
  for (const e of document.querySelectorAll(signs)) {
    const role = e.getAttribute('role'), text = (e.textContent || '').trim();
    const waits = e.getAttribute('aria-busy') === 'true' || (role === 'progressbar' && !e.hasAttribute('aria-valuenow'))
      || (text.length < 40 && says.test(text))
      || (!text && /spinner|loader|loading/i.test(e.getAttribute('class') || '') && e.getAnimations({subtree: true}).some(a => a.playState === 'running'));
    if (waits && seen(e)) return `${e.tagName}.${e.id}.${e.getAttribute('class') || ''}`.slice(0, 200);
  }
  return '';
})()
"""
MUTATION_JS = """
(() => {
  window.__nsLastMutation = performance.now();
  const start = () => new MutationObserver(() => { window.__nsLastMutation = performance.now(); })
    .observe(document, {subtree: true, childList: true, attributes: true, characterData: true});
  if (document.documentElement) start(); else document.addEventListener('readystatechange', start, {once: true});
})();
"""
QUIET_FOR_JS = "() => window.__nsLastMutation === undefined ? 1e9 : performance.now() - window.__nsLastMutation"

# Traces an automated browser leaves, which a bot check reads and answers with a challenge it then never ends
# (a "Just a moment..." page that reloads itself forever). The browser starts without the automation switch and
# the page gets the values a person's browser has. It changes no behavior of the app under test.
# Only the Blink feature: a second --disable-features would replace the list Playwright passes (the last one wins),
# and the browser would then run with features turned back on that the sign-in window had off.
STEALTH_ARGS = ["--disable-blink-features=AutomationControlled"]
# Chromium asks a server of Google what the fields of each form are, by a number made from their names. Here it asks nobody:
# nothing answers at that address. (Not --disable-features, for the reason above.)
QUIET_ARGS = ["--autofill-server-url=http://127.0.0.1:9/"]
STEALTH_IGNORED_DEFAULT_ARGS = ["--enable-automation"]
STEALTH_JS = """
(() => {
  const def = (obj, key, getter) => { try { Object.defineProperty(obj, key, {get: getter, configurable: true}); } catch (e) {} };
  // navigator.webdriver is true under automation; a person's browser has it false (or absent).
  def(Navigator.prototype, 'webdriver', () => false);
  if (!navigator.languages || !navigator.languages.length) def(Navigator.prototype, 'languages', () => ['en-US', 'en']);
  if (!navigator.plugins || navigator.plugins.length === 0) {
    const mk = (name) => ({name, filename: 'internal-pdf-viewer', description: 'Portable Document Format', length: 1});
    const list = ['PDF Viewer', 'Chrome PDF Viewer', 'Chromium PDF Viewer', 'Microsoft Edge PDF Viewer', 'WebKit built-in PDF'].map(mk);
    def(Navigator.prototype, 'plugins', () => list);
  }
  // window.chrome exists in every Chrome page and is missing in a bare automated one.
  if (!window.chrome) { try { Object.defineProperty(window, 'chrome', {value: {runtime: {}, app: {isInstalled: false}, loadTimes: () => ({}), csi: () => ({})}, configurable: true}); } catch (e) {} }
  // Notification permission: automation reports "denied" for a query that says "default". The answer stays the
  // browser's own PermissionStatus (apps call addEventListener on it; WhatsApp Web does), only its state is fixed.
  try {
    const q = navigator.permissions && navigator.permissions.query.bind(navigator.permissions);
    if (q) navigator.permissions.query = (p) => q(p).then((s) => {
      if (p && p.name === 'notifications' && s && s.state === 'denied' && Notification.permission !== 'denied') {
        try { Object.defineProperty(s, 'state', {get: () => 'prompt', configurable: true}); } catch (e) {}
      }
      return s;
    });
  } catch (e) {}
})();
"""
# Drawn only in recordings: a dot where the mouse is, and a ring where it clicks.
CURSOR_JS = """
(() => {
  if (window !== window.top) return;
  const add = () => {
    const dot = document.createElement('div');
    dot.style.cssText = 'position:fixed;z-index:2147483647;pointer-events:none;width:18px;height:18px;margin:-9px 0 0 -9px;' +
      'border-radius:50%;background:rgba(239,68,68,.85);border:2px solid #fff;box-shadow:0 0 6px rgba(0,0,0,.5);left:-40px;top:-40px;transition:left .05s,top .05s';
    document.documentElement.appendChild(dot);
    addEventListener('mousemove', (e) => { dot.style.left = e.clientX + 'px'; dot.style.top = e.clientY + 'px'; }, true);
    addEventListener('mousedown', (e) => {
      const ring = document.createElement('div');
      ring.style.cssText = 'position:fixed;z-index:2147483647;pointer-events:none;width:36px;height:36px;margin:-18px 0 0 -18px;' +
        'border-radius:50%;border:3px solid rgba(239,68,68,.9);left:' + e.clientX + 'px;top:' + e.clientY + 'px;transition:all .5s;opacity:1';
      document.documentElement.appendChild(ring);
      requestAnimationFrame(() => { ring.style.transform = 'scale(1.8)'; ring.style.opacity = '0'; });
      setTimeout(() => ring.remove(), 600);
    }, true);
  };
  if (document.documentElement) add(); else addEventListener('DOMContentLoaded', add, {once: true});
})();
"""
HISTORY_KEYS = {"alt+left": "back", "alt+right": "forward"}
WAITED_FOR = {"document", "xhr", "fetch", "script", "stylesheet"}  # images and fonts do not change what can be clicked


SNAPSHOT_JS = r"""
(opts) => {
  opts = opts || {};
  const PREFIX = opts.prefix || 'e';
  const ROLE_BY_TAG = {CANVAS:'canvas', A:'link', BUTTON:'button', SELECT:'combobox', TEXTAREA:'textbox', LI:'listitem',
    H1:'heading', H2:'heading', H3:'heading', H4:'heading', LABEL:'label', P:'paragraph', SUMMARY:'button', OPTION:'option'};
  const inputRole = (el) => {
    const t = (el.getAttribute('type') || 'text').toLowerCase();
    if (t === 'checkbox') return 'checkbox';
    if (t === 'radio') return 'radio';
    if (['button','submit','reset'].includes(t)) return 'button';
    if (t === 'file') return 'button';
    if (t === 'hidden') return null;
    return 'textbox';
  };
  // Web components keep their controls in a shadow root of their own: every one of them is a part of the page.
  const roots = [document];
  const walk = (root) => { const got = []; for (const e of root.querySelectorAll('*')) { got.push(e);
    if (e.shadowRoot) { roots.push(e.shadowRoot); got.push(...walk(e.shadowRoot)); } } return got; };
  const all = document.body ? walk(document.body) : [];
  const find = (sel) => roots.flatMap(r => [...r.querySelectorAll(sel)]);
  // What an element is in, as it is drawn: the slot it is shown in, its parent, or the component around its shadow root.
  const around = (el) => el.assignedSlot || el.parentElement || (el.getRootNode() instanceof ShadowRoot ? el.getRootNode().host : null);
  const near = (el, sel) => { for (let e = el; e; e = around(e)) if (e.matches(sel)) return e; return null; };
  const inside = (el, box) => { for (let e = el; e; e = around(e)) if (e === box) return true; return false; };
  const textOf = (el) => { let t = (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim();
    if (!t && roots.length > 1)  // a button of a component whose words are the page's own: <my-button>Post</my-button>
      t = [...el.querySelectorAll('slot')].flatMap(s => s.assignedNodes({flatten: true})).map(n => n.innerText || n.textContent || '').join(' ').replace(/\s+/g, ' ').trim();
    return t; };
  // A picture button in front of a file field that is not shown: <label for=photo>Add photo</label>.
  const fileOf = (el) => el.tagName === 'INPUT' ? (el.type === 'file' ? el : null) : el.tagName === 'LABEL' && el.control && el.control.type === 'file' ? el.control : null;
  // A row's text with each dropdown read as its chosen value, not as all its options ("Paid", not "New Paid Shipped").
  const rowText = (el) => { let t = textOf(el);
    for (const sel of el.querySelectorAll('select')) { const all = textOf(sel); const o = sel.selectedOptions[0];
      if (all) t = t.replace(all, o ? textOf(o) : ''); }
    return t.replace(/\s+/g, ' ').trim(); };
  const nameOf = (el) => {
    const aria = el.getAttribute('aria-label'); if (aria) return aria.trim();
    const lb = el.getAttribute('aria-labelledby');
    if (lb) { const n = lb.split(/\s+/).map(id => el.getRootNode().getElementById(id)).filter(Boolean).map(textOf).join(' '); if (n) return n; }
    if (el.id) { const l = el.getRootNode().querySelector(`label[for="${CSS.escape(el.id)}"]`); if (l) return textOf(l); }
    if (el.tagName === 'INPUT' && ['button', 'submit', 'reset'].includes((el.type || '').toLowerCase()))
      return (el.value || el.getAttribute('title') || (el.type === 'submit' ? 'Submit' : '')).trim();  // classic ASP buttons
    if (el.tagName === 'INPUT' && el.type === 'file') return (el.getAttribute('title') || el.getAttribute('name') || 'Choose file').trim();
    if (el.tagName === 'INPUT' && el.type === 'image') return (el.getAttribute('alt') || el.getAttribute('title') || '').trim();
    if (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') return (el.getAttribute('placeholder') || el.getAttribute('title') || el.getAttribute('name') || '').trim();
    const t = rowText(el); if (t) return t.slice(0, 80);
    return (el.getAttribute('title') || el.getAttribute('alt') || '').trim();
  };
  // An entry of a list (a chat, a mail, a search result) built as one clickable box: its text is its title, then
  // what it shows now (a time, the last message, a count). The title is its name; the rest is another text at the
  // next visit, and a tool that clicked "Ada 11:45 see you" would never find it again.
  const entryOf = (el, role) => {
    if (role !== 'button' || ['BUTTON', 'INPUT', 'A'].includes(el.tagName)) return null;
    if (el.getAttribute('aria-label') || el.getAttribute('aria-labelledby')) return null;
    if (!near(el, 'li, [role=row], [role=listitem], [role=option], article')) return null;
    const lines = (el.innerText || '').split(/[\n\t]+/).map(s => s.replace(/\s+/g, ' ').trim()).filter(Boolean);
    if (lines.length < 2) return null;
    let i = lines[0].length <= 2 ? 1 : 0;  // the initials shown for a missing picture are not the title
    const named = Array.from(el.querySelectorAll('[title], h1, h2, h3, h4, h5, [role=heading]'))
      .map(e => [(e.getAttribute('title') || '').replace(/\s+/g, ' ').trim() || textOf(e), textOf(e)])
      .find(([t, shown]) => t && shown && lines.slice(0, 3).includes(shown));
    if (named) i = lines.indexOf(named[1]);
    const name = (named ? named[0] : lines[i]).slice(0, 120);
    const detail = lines.filter((_, k) => k !== i).join(' ').slice(0, 120);
    return /[\p{L}\p{N}]/u.test(name) && detail ? {name, detail} : null;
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
      parts.unshift(el.tagName.toLowerCase() + i);
      el = el.parentElement || (el.getRootNode() instanceof ShadowRoot ? el.getRootNode().host : null);
    }
    return parts.join('/');
  };
  const unique = (sel) => { try { return find(sel).length === 1; } catch (e) { return false; } };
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
    const row = near(el, 'li, tr, [role=row], [role=listitem], article');
    if (row && row !== el) { const t = textOf(row); if (t) return t.slice(0, 60); }
    const form = near(el, 'form, fieldset, [role=dialog], dialog');
    if (form && form !== el) {
      const lg = form.querySelector('legend, h1, h2, h3, [role=heading]');
      return (form.getAttribute('aria-label') || (lg && textOf(lg)) || form.getAttribute('id') || '').slice(0, 60);
    }
    return '';
  };
  const hintsOf = (el, role) => {
    const h = {};
    const css = stableSelector(el); if (css) h.css = css;
    if (el.tagName === 'A' && el.getAttribute('href')) {
      const raw = el.getAttribute('href');
      if (/^\s*javascript:/i.test(raw)) {
        // A script link (an ASP.NET postback, javascript:void(0) with an onclick) runs in the page: not a link out.
        h.href = raw.trim().slice(0, 120);
      } else {
        try {
          const u = new URL(el.href, location.href);
          if (u.origin !== location.origin) { h.href = u.href.slice(0, 120); h.external = '1'; }
          else h.href = (u.pathname + u.search + u.hash).slice(0, 120);
        } catch (e) { h.href = raw.slice(0, 120); }
        // A page of the same site in a new window is still the app (a report, a print preview).
        if (el.getAttribute('target') === '_blank' && !h.external) h.popup = '1';
      }
    }
    const ph = el.getAttribute('placeholder'); if (ph) h.placeholder = ph.slice(0, 60);
    // Said in no language: the icon a button shows, a field that takes rich or many-line text, a search form.
    if (role === 'button') { const ic = el.querySelector('[data-icon]'); if (ic) h.icon = ic.getAttribute('data-icon').slice(0, 40); }
    if (role === 'textbox' && (el.isContentEditable || el.tagName === 'TEXTAREA')) h.editor = '1';
    if (role === 'textbox' && near(el, '[role=search], search')) h.search = '1';
    if (el.tagName === 'INPUT') { const t = (el.getAttribute('type') || 'text').toLowerCase(); if (!['text','checkbox','radio','button','submit'].includes(t)) h.type = t; }
    if (fileOf(el)) h.type = 'file';
    if (el.required || el.getAttribute('aria-required') === 'true') h.required = '1';
    const ex = el.getAttribute('aria-expanded'); if (ex) h.expanded = ex;
    if (el.tagName === 'SELECT') h.options = Array.from(el.options).slice(0, 60).map(o => textOf(o)).join(' | ');
    const ctx = contextOf(el); if (ctx && ctx !== nameOf(el)) h.context = ctx;
    // A notification (a toast, "v14.6 is here! Dismiss"): on the screen for a while, not part of where it is.
    if (near(el, '[aria-live]:not([aria-live="off"]), [role=alert], [role=status], [role=log]')) h.live = '1';
    return h;
  };
  // A modal, a popover or a banner on top hides what is under it: those elements are on the page,
  // but a click lands on the overlay. Only what the topmost element at its center belongs to counts.
  const covered = (el) => {
    const r = el.getBoundingClientRect();
    const x = Math.min(Math.max(r.left + r.width / 2, 1), innerWidth - 1);
    const y = Math.min(Math.max(r.top + r.height / 2, 1), innerHeight - 1);
    let hit = document.elementFromPoint(x, y);
    while (hit && hit.shadowRoot) { const h = hit.shadowRoot.elementFromPoint(x, y); if (!h || h === hit) break; hit = h; }
    return !!hit && !inside(hit, el) && !inside(el, hit);
  };
  // Screen offset of this document's viewport. A frame's comes from the driver: its window reports the top one's.
  const offX = opts.ox !== undefined ? opts.ox : window.screenX + Math.max(0, (outerWidth - innerWidth) / 2);
  const offY = opts.oy !== undefined ? opts.oy : window.screenY + Math.max(0, outerHeight - innerHeight);
  // Text an element holds itself, not through its children: "2 matches" in a <span>, a result in a <div>.
  const ownText = (el) => { let t = ''; for (const c of el.childNodes) if (c.nodeType === 3) t += c.textContent; return t.replace(/\s+/g, ' ').trim(); };
  const TEXT_ROLES = ['heading','label','paragraph','listitem','status','alert','log','note','caption','definition','term'];
  const TEXT_TAGS = new Set(['DIV','SPAN','TD','TH','DD','DT','STRONG','B','EM','I','CODE','SMALL','PRE','OUTPUT','FIGCAPTION','BLOCKQUOTE','SECTION','ARTICLE']);
  // A row of a list made of plain <div>s (search results, cards, a feed): it has two or more siblings alike.
  const sigOf = (el) => el.tagName + '.' + Array.from(el.classList).map(c => c.replace(/\d+/g, '')).sort().join('.');
  const alike = (el) => {
    const p = el.parentElement; if (!p || p.children.length < 3) return 0;
    const s = sigOf(el); let k = 0; for (const c of p.children) if (sigOf(c) === s) k++; return k;
  };
  // Inside a code editor: its lines, and its widgets (a placeholder is contenteditable=false inside it).
  const inEditor = (el) => !!(el.parentElement && el.parentElement.closest('[contenteditable=""], [contenteditable="true"], [contenteditable="plaintext-only"]'));
  const reported = new Set(); const rows = new Set(); const blocks = new Set();
  const within = (el, set) => { for (let p = around(el); p; p = around(p)) if (set.has(p)) return true; return false; };
  const out = []; const texts = [];
  const addText = (t) => { if (t && t.length < 200 && !texts.includes(t)) texts.push(t); };
  let n = 0;
  find('[data-ns-id]').forEach(e => e.removeAttribute('data-ns-id'));
  for (const el of all) {
    if (!visible(el)) continue;
    let role = el.getAttribute('role') || (el.tagName === 'INPUT' ? inputRole(el) : ROLE_BY_TAG[el.tagName]);
    if (role === 'label' && fileOf(el) && !visible(fileOf(el))) role = 'button';
    if (!role && el.tagName === 'OUTPUT') role = 'status';
    if (!role && el.getAttribute('aria-live') && el.getAttribute('aria-live') !== 'off') role = 'status';
    // A code editor (CodeMirror, Monaco's content, a rich text field) is an editable <div>.
    if (!role && el.isContentEditable && !inEditor(el)) role = 'textbox';
    const handler = el.onclick || el.getAttribute('onclick');
    let byCursor = false;
    if (!role && (handler || (el.tagName === 'DIV' && getComputedStyle(el).cursor === 'pointer'))) { role = 'button'; byCursor = !handler; }
    // An old DHTML menu title opens its menu on mouse over and has no click handler at all. A box that only
    // keeps its open menu open (it holds the menu's links) is not a control.
    if (!role && (el.onmouseover || el.getAttribute('onmouseover') || el.getAttribute('onmouseenter'))
        && !el.querySelector('a, button, input, select, textarea')) role = 'menuitem';
    if (!role) {
      if (inEditor(el) || within(el, reported) || within(el, blocks) || covered(el)) continue;
      // Code (generated code, a snippet) is one text, not a text per highlighted token.
      if (el.tagName === 'PRE' || (el.tagName === 'CODE' && (el.innerText || '').includes('\n'))) { blocks.add(el); const t = (el.innerText || '').trim().slice(0, 1500); if (t && !texts.includes(t)) texts.push(t); continue; }
      if (TEXT_TAGS.has(el.tagName) && ownText(el)) addText(textOf(el));
      // Bare <div>s are layout; a list's rows share a class (or are <tr>, <article>).
      // A row of a data table (one with a header row) is a row even when a search leaves only one.
      const dataRow = el.tagName === 'TR' && el.parentElement && el.parentElement.tagName === 'TBODY'
          && el.closest('table').tHead && !el.closest('nav');
      if (((['TR','ARTICLE'].includes(el.tagName) || (['DIV','SECTION'].includes(el.tagName) && el.classList.length))
          && alike(el) >= 3 || dataRow) && !within(el, rows)) {
        const t = rowText(el);
        if (t.length >= 2 && t.length < 200) role = 'listitem';
      }
      if (!role) continue;
    }
    // cursor: pointer is inherited, so the inner parts of a clickable control are not controls of their own.
    if (byCursor && within(el, reported)) continue;
    if (inEditor(el)) continue;
    // The clickable box around a message field (a click puts the cursor in it) is the field, not a button.
    if (byCursor && el.querySelector('[contenteditable=""], [contenteditable="true"], [contenteditable="plaintext-only"], textarea')) { reported.add(el); continue; }
    const interactive = ['link','button','combobox','textbox','checkbox','radio','tab','menuitem','option','switch','canvas'].includes(role);
    // A canvas takes input wherever nothing lies on it (a welcome overlay covers only its middle); one that
    // ignores the mouse only shows what another canvas above it draws.
    const isCanvas = el.tagName === 'CANVAS';
    if (isCanvas && getComputedStyle(el).pointerEvents === 'none') continue;
    const entry = entryOf(el, role);
    let name = entry ? entry.name : nameOf(el) || (isCanvas ? 'Canvas' : '');
    // A field named by its placeholder keeps that name when the page takes the placeholder away with the first letter.
    if (role === 'textbox') { if (name) el.__nsName = name; else name = el.__nsName || ''; }
    if (!isCanvas && covered(el)) continue;
    if (!interactive) {
      if (TEXT_ROLES.includes(role)) addText(textOf(el));
      if (role !== 'listitem') continue;
      // List items are reported as elements too: double click often edits them, and reads list them.
      rows.add(el);
    } else {
      reported.add(el);
    }
    const r = el.getBoundingClientRect();
    const states = [];
    if (el.checked || el.getAttribute('aria-checked') === 'true') states.push('checked');
    if (el.disabled || el.getAttribute('aria-disabled') === 'true') states.push('insensitive');
    if (el.getRootNode().activeElement === el) states.push('focused');
    if (role === 'textbox') states.push('editable');
    let actions = ['click'];
    if (el.tagName === 'CANVAS') actions = ['click', 'drag'];
    if (role === 'textbox') actions = ['type', 'click'];
    if (role === 'combobox') actions = ['click', 'select'];
    if (role === 'listitem') actions = ['double_click'];
    n += 1; const id = PREFIX + n; el.setAttribute('data-ns-id', id);
    let value = (typeof el.value === 'string' && !['checkbox', 'radio', 'button'].includes(role) && el.tagName !== 'BUTTON') ? el.value : null;
    if (fileOf(el)) value = [...fileOf(el).files].map(f => f.name).join(', ') || null;
    // A dropdown holds the option it shows ("Active"), not the code behind it ("active").
    if (el.tagName === 'SELECT') { const o = el.selectedOptions[0]; value = o ? textOf(o) : ''; }
    // A combo box built from a button shows its choice inside it: "Language" holds "PHP".
    if (value === null && role === 'combobox' && !el.isContentEditable) { const t = textOf(el); if (t && t !== name) value = t.slice(0, 120); }
    if (value === null && el.isContentEditable) {
      value = (el.innerText || '').replace(/\u200b/g, '').replace(/\n+$/, '').slice(0, 2000);
      // An empty editor shows a placeholder widget ("Insert your regular expression here"): that is not its text.
      const widgets = Array.from(el.querySelectorAll('[contenteditable=false]')).map(w => w.innerText || '').join('');
      if (widgets && value.replace(/\s+/g, '') === widgets.replace(/\s+/g, '')) value = '';
    }
    const attrs = hintsOf(el, role);
    if (entry) { attrs.detail = entry.detail; delete attrs.context; }
    out.push({id, role, name: name.slice(0, 120), value,
      states, actions, path: pathOf(el), attrs,
      bbox: [Math.round(r.left + offX), Math.round(r.top + offY), Math.round(r.width), Math.round(r.height)]});
  }
  // A canvas (a whiteboard, a chart) has no elements for what is drawn on it: a coarse grid of the cells
  // that differ from its background tells whether an action drew something.
  const inks = [];
  find('canvas').forEach(cv => {
    const r = cv.getBoundingClientRect();
    if (r.width < 100 || r.height < 100 || !visible(cv)) return;
    try {
      const W = 120, H = 72, GW = 20, GH = 12, c = document.createElement('canvas'); c.width = W; c.height = H;
      const g = c.getContext('2d'); g.drawImage(cv, 0, 0, W, H);
      const d = g.getImageData(0, 0, W, H).data, count = {};
      for (let i = 0; i < d.length; i += 4) { const k = d.slice(i, i + 4).join(','); count[k] = (count[k] || 0) + 1; }
      const bg = Object.keys(count).sort((a, b) => count[b] - count[a])[0].split(',').map(Number);
      const cells = new Set();
      for (let i = 0; i < d.length; i += 4) {
        const diff = Math.abs(d[i] - bg[0]) + Math.abs(d[i+1] - bg[1]) + Math.abs(d[i+2] - bg[2]) + Math.abs(d[i+3] - bg[3]);
        if (diff > 48) { const p = i / 4; cells.add(Math.floor((p % W) * GW / W) + ',' + Math.floor(Math.floor(p / W) * GH / H)); }
      }
      inks.push(`canvas ${Math.round(r.width)}x${Math.round(r.height)}: ${cells.size ? `drawn in ${cells.size} of ${GW * GH} cells` : 'empty'}`);
    } catch (e) { /* a canvas with pictures of another site cannot be read */ }
  });
  // Data tables as records: the header row names the columns, each body row is one record. A cell's value is
  // what it shows: a dropdown's chosen option, a field's text, a checkbox's state.
  const cellValue = (td) => {
    const ctl = td.querySelector('select, input:not([type=hidden]), textarea');
    if (ctl && ctl.tagName === 'SELECT') { const o = ctl.selectedOptions[0]; return o ? textOf(o) : ''; }
    if (ctl && ['checkbox', 'radio'].includes(ctl.type)) return textOf(td) || (ctl.checked ? 'true' : 'false');
    if (ctl) return ctl.value;
    const img = td.querySelector('img[alt]'); const t = rowText(td);
    return t || (img ? img.alt : '');
  };
  const tables = [];
  for (const table of find('table')) {
    if (table.closest('nav') || !table.tBodies.length) continue;
    const tr = table.getBoundingClientRect(); if (tr.width < 2 || tr.height < 2) continue;
    let head = table.tHead ? table.tHead.rows[table.tHead.rows.length - 1] : null;
    // A line over the whole table ("Distance: 585km. Time: 5:53.") sums it up and names no column.
    if (head && [...head.cells].some(c => c.colSpan > 1) && ![...head.cells].some(c => c.tagName === 'TH')) {
      for (const c of head.cells) {
        const t = (c.innerText || '').replace(/\s+/g, ' ').trim();
        if (/\d/.test(t) && t.length < 200 && !texts.includes(t)) texts.unshift(t);
      }
      head = null;
    }
    const body = [...table.tBodies].flatMap(b => [...b.rows]);
    const first = head || (body[0] && [...body[0].cells].every(c => c.tagName === 'TH') ? body[0] : null);
    if (!first) continue;
    const columns = [...first.cells].map(c => textOf(c).replace(/[\u25b2\u25bc\u2191\u2193]/g, '').trim());
    const rows = body.filter(r => r !== first && r.getBoundingClientRect().height >= 2)
      .map(r => [...r.cells].map(cellValue)).filter(r => r.some(Boolean)).slice(0, 200);
    if (columns.some(Boolean)) tables.push({columns, rows});
  }
  // Confirmations and errors the app shows after an action ("Saved", "The customer was changed").
  const messages = [];
  for (const m of find('[role=alert], [role=status], [aria-live=polite], [aria-live=assertive], .messagelist li, .alert, .toast, .flash, .notification, .errornote, .errorlist li')) {
    const r = m.getBoundingClientRect(); const t = textOf(m);
    if (r.width >= 2 && r.height >= 2 && t && t.length < 300 && !messages.includes(t)) messages.push(t);
  }
  // "Prove your humanity", "Just a moment...": the site wants to know that a person is there. Said in the title or a
  // heading of a page with little else on it, or asked in the window of a CAPTCHA service.
  const ASKS = /\b(prove (your humanity|(that )?you(['\u2019]| a)re (a )?human)|(verify|confirm) (that )?you(['\u2019]| a)re (a )?(human|person|not a (ro)?bot)|are you (a )?(human|robot)|human verification|checking your browser)\b|^just a moment|insan oldu\u011funu(zu)? (do\u011frula|kan\u0131tla)/i;
  let human = '';
  if (window === top) {
    if (out.length <= 15) human = [document.title, ...find('h1, h2, h3, [role=heading]').filter(visible).map(textOf)].find(t => t.length < 120 && ASKS.test(t)) || '';
    if (!human && find('iframe').some(f => /recaptcha\/(api2|enterprise)\/bframe|hcaptcha\.com\/.*challenge|challenges\.cloudflare\.com|arkoselabs|funcaptcha/.test(f.src || '') && visible(f)
        && f.getBoundingClientRect().height >= 200)) human = 'a CAPTCHA';
  }
  return {title: document.title, url: location.href, human, elements: out, texts: [...inks, ...texts].slice(0, 60),
          tables: tables.slice(0, 5), messages: messages.slice(0, 10), ox: offX, oy: offY};
}
"""


def upload_file(path: str) -> tuple[str, str | None]:
    """The file to upload, or why not. Hidden files and folders (.ssh, .env) hold keys: they are never uploaded."""
    file = Path(path.strip()).expanduser()
    if not path.strip() or not file.is_file():
        return "", f"no file at {path!r}: give the full path of a file on this computer"
    if any(p.startswith(".") for q in (file.absolute(), file.resolve()) for p in q.parts):
        return "", f"{path!r} is a hidden file or in a hidden folder: such files are never uploaded"
    return str(file.resolve()), None


NO_LOGIN = ("not submitted: you chose not to log in to this site, so its login form is never sent. "
            "Explore what is open without logging in")
# Is the target inside an element the mouse hovers (a CSS :hover menu), or is the mouse on a mouse-over menu title
# (an onmouseover handler)? The mouse position is on the page; the target may be in a frame, so it is moved into
# the target document's coordinates by the difference of the two boxes of the target.
HOVER_MENU_JS = """(el, m) => {
  for (let a = el.parentElement; a && a !== document.body && a !== document.documentElement; a = a.parentElement)
    if (a.matches(':hover')) return true;
  const r = el.getBoundingClientRect();
  const under = document.elementFromPoint(m.mx - (m.bx - r.left), m.my - (m.by - r.top));
  for (let u = under; u && u !== document.body; u = u.parentElement)
    if (u.onmouseover || u.getAttribute('onmouseover') || u.getAttribute('onmouseenter')) return true;
  return false;
}"""
# A confirm() that asks this is answered Cancel (with the always dangerous words of agents/safety.py).
def _get_logger(name: str) -> Any:
    """nightskill's logger, or the standard one in the sandbox image (it has the drivers and nothing else)."""
    try:
        from nightskill.log import get_logger
    except ImportError:
        import logging

        class _Log:  # structlog style calls: log.warning("event", key=value)
            def __init__(self, base: logging.Logger) -> None:
                self.base = base

            def __getattr__(self, level: str) -> Any:
                return lambda event, **kw: getattr(self.base, level)("%s %s", event, kw)

        return _Log(logging.getLogger(name))
    return get_logger(name)


def _mouse_mode(arg: Any) -> str:
    """The human mouse setting: the driver's own argument, else the settings (else the environment)."""
    try:
        from nightskill.config import get_settings, mouse_mode
    except ImportError:  # the sandbox image
        value = os.environ.get("NIGHTSKILL_HUMAN_MOUSE", "auto") if arg is None else arg
        text = str(value).strip().lower()
        if text in ("auto", "always", "off"):
            return text
        return "always" if text in ("1", "true", "yes", "on") or value is True else "off"
    return mouse_mode(get_settings().human_mouse if arg is None else arg)


# What a confirm() must never be answered OK to, also where nightskill.agents.safety is not installed.
CONFIRM_DANGER_RX = re.compile(r"\b(send|pay|purchase|transfer|submit (the )?order|log ?out|sign ?out|log ?off|"
                               r"erase|wipe|reset all|terminate|close (the|your) account)\b", re.I)
CONFIRM_NO_RX = re.compile(r"\b(delete|remove|discard|void|archive|permanently|cancel (the|this|your))\b", re.I)
TEXT_ROLES = {"textbox", "combobox", "searchbox", "listitem"}  # what typing can go into (a list item edits in place)
# Is the element under a notification? Checked where a click would land: its center.
NOTIFICATION_ON_TOP = """(el) => {
  const r = el.getBoundingClientRect();
  const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
  return !!hit && !el.contains(hit) && !!hit.closest('[aria-live]:not([aria-live="off"]), [role=alert], [role=status], [role=log]');
}"""
ARIA_ROLES = {"button", "link", "textbox", "checkbox", "radio", "combobox", "tab", "menuitem", "option", "switch", "listitem"}


def _short_error(exc: Exception) -> str:
    """The first line and the end of Playwright's call log: the end says why ("<div class=modal>
    intercepts pointer events"), which is what the explorer needs to recover."""
    lines = [ln.strip() for ln in str(exc).splitlines() if ln.strip()]
    if not lines:
        return type(exc).__name__
    head, tail = lines[0][:160], " | ".join(lines[1:])[-260:]
    return f"{type(exc).__name__}: {head}" + (f" ... {tail}" if tail else "")


_CA_TRUSTED = False


def _trust_environment_cas() -> None:
    """Once per process, before the first browser starts: trust the CAs of a TLS-inspecting proxy."""
    global _CA_TRUSTED
    if _CA_TRUSTED:
        return
    _CA_TRUSTED = True
    try:
        from nightskill.sandbox.trust import trust_in_browser

        trust_in_browser()
    except Exception as exc:  # noqa: BLE001 - a missing tool must not stop the browser
        get_logger = _get_logger

        get_logger(__name__).warning("ca_trust_failed", error=str(exc))


def has_screen() -> bool:
    """Whether a browser window can open here: Windows and macOS always, Linux with an X or Wayland display."""
    return sys.platform in ("darwin", "win32") or bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def headless_default() -> bool:
    """NIGHTSKILL_BROWSER_HEADLESS=1 (the lite mode sets it): no window, the page's own pixels are the screen.
    Unset, the browser opens as a window where there is a screen and headless where there is none (a server, CI,
    `nightskill daemon --web-only` over SSH): a window there would close at once and fail every tool."""
    value = os.environ.get("NIGHTSKILL_BROWSER_HEADLESS", "").strip().lower()
    if value:
        return value in ("1", "true", "yes", "on")
    return not has_screen()


NO_SCREEN_RX = re.compile(r"Missing X server or \$DISPLAY|cannot open display|Looks like you launched a headed browser "
                          r"without having a XServer running", re.I)


def launch_problem(exc: BaseException) -> str:
    """The reason a browser launch failed, first: Playwright puts it deep in a long log ("Target page, context or
    browser has been closed ... Browser logs: ... Missing X server or $DISPLAY")."""
    text = str(exc)
    if NO_SCREEN_RX.search(text):
        return ("no screen to open the browser window on (DISPLAY is not set): set NIGHTSKILL_BROWSER_HEADLESS=1, or "
                "run under xvfb-run. Playwright said: " + text.splitlines()[0][:200])
    return text


def _env(name: str) -> str:
    return os.environ.get(name, "").strip()


def window_launch_args(extra: list[str] | None = None) -> dict[str, Any]:
    """The browser flags of every window nightskill opens: the run's browser and the --account sign-in window use
    the same ones, so a site meets the same browser after you signed in as while you did."""
    return {"args": [*(extra or []), "--no-first-run", "--test-type", *STEALTH_ARGS, *QUIET_ARGS],
            "ignore_default_args": STEALTH_IGNORED_DEFAULT_ARGS}


# Chromium opens a profile once: what it says when another browser has it.
IN_USE_RX = re.compile(r"ProcessSingleton|profile (?:appears to be|is already) in use|existing browser session", re.I)


def _accounts(name: str) -> Any:
    """A function of nightskill.accounts, or None in the sandbox image: it ships the drivers only, and nobody signs
    in as themselves there."""
    try:
        from nightskill import accounts
    except ImportError:
        return None
    return getattr(accounts, name)


class BrowserDriver(UIDriver):
    """A Chromium page the agents drive. Three ways to get the browser, from least to most like a person's:

    * a fresh browser per app (the default): a clean, throwaway sandbox, new to every site each time;
    * NIGHTSKILL_BROWSER_PROFILE_DIR: one browser profile kept on disk, so cookies, logins and history carry over
      from run to run and a site meets the same returning browser. With NIGHTSKILL_BROWSER_CHANNEL=chrome (or
      msedge) it is the installed Google Chrome itself, not Playwright's Chromium;
    * NIGHTSKILL_BROWSER_CDP_URL: your own Chrome, already running with --remote-debugging-port, on your machine
      and your network. The agent works in tabs of its own and never closes your browser.
    """

    name = "browser"

    def __init__(self, screen: tuple[int, int] = (1280, 800), headless: bool | None = None,
                 record_video_dir: str | None = None, profile_dir: str | None = None, channel: str | None = None,
                 cdp_url: str | None = None, human_mouse: bool | str | None = None) -> None:
        self.screen = screen
        # The mouse travels and clicks the way a person's does (drivers/human_mouse.py). None: the setting, read
        # at each launch, so the Settings page switch applies to the next run.
        self._human_mouse_arg = human_mouse
        self.human_mouse = "auto"  # auto | always | off
        self._mouse: tuple[float, float] | None = None  # where the mouse is on the agent's page
        self._watched: dict[str, list[str]] = {}  # host -> bot detection seen there (auto mode; kept for the run)
        self._frames: dict[str, Any] = {}  # id prefix of the last snapshot -> the frame its elements are in
        self._openers: list[Any] = []  # the windows under the popup the agent is in (empty: the app's own window)
        self._confirm = False  # the last action was meant to delete or send: see Action.confirm
        self._dialog_log: list[str] = []  # browser dialogs since the last snapshot
        self._closed_popups: list[str] = []  # by the running action
        self._looked_at = ""  # the page url last looked at for it
        self.account_profile = False  # the window you signed in to with learn --account (accounts.py)
        self.cdp_url = cdp_url if cdp_url is not None else _env("NIGHTSKILL_BROWSER_CDP_URL")
        self.profile_dir = profile_dir if profile_dir is not None else _env("NIGHTSKILL_BROWSER_PROFILE_DIR")
        self._given_profile = self.profile_dir
        self._start_url = ""
        self.channel = channel if channel is not None else _env("NIGHTSKILL_BROWSER_CHANNEL")
        # Record every page as a video (a demo, a bug report). The mouse is drawn on the page, as a video of the
        # page has no cursor of its own.
        self.record_video_dir = record_video_dir
        self._captchas: dict[str, Any] = {}  # what captcha_find saw (drivers/captcha_dom.py)
        # Headless: screenshots and coordinates are the page's viewport, not a desktop's screen. Used where
        # there is no sandbox desktop (lite mode): a headed browser on your own machine would make the
        # screenshots show your whole screen.
        self.headless = headless_default() if headless is None else headless
        # Screenshots and clicks in the page's own pixels: no sandbox screen, or a browser that is someone's own
        # window on their desktop (a full screen grab would show the rest of their screen).
        self.viewport_only = self.headless or bool(self.cdp_url) or _env("NIGHTSKILL_BROWSER_VIEWPORT").lower() in (
            "1", "true", "yes", "on")
        self.app: dict[str, Any] = {}
        # A saved login for the site (nightskill/sessions.py), given with the launch. Kept apart from self.app so
        # it never shows up where the app spec goes (events, state, logs).
        self._session: dict[str, Any] | None = None
        self._session_added = False
        self._pw = None
        self._browser = None
        self._context = None
        self.page = None
        self._last: list[Element] = []
        self._endless: set[str] = set()  # signs of loading that did not go away (see settle)
        self._requests: dict[Any, float] = {}  # open requests -> when they started
        self._ticks: dict[tuple[str, str, str], dict[str, Any]] | None = None  # check boxes clicked, as they were (watch_ticks)
        self._traffic: list[Any] | None = None  # the page's data requests, kept while a run looks for them (record)
        self.load_error = ""  # why the last page load failed (net::ERR_CERT_AUTHORITY_INVALID ...), or ""
        self.http_status: int | None = None  # HTTP status of the last page the main frame loaded
        self.cert_chain: list[str] = []

    async def launch(self, app: dict[str, Any], keep: bool = False) -> None:
        """Open the app. keep: the same app is open already, so go on in its browser (a new tab, the same cookies
        and local storage) instead of a clean one."""
        from playwright.async_api import async_playwright

        app = dict(app)
        if app.get("kind", "web") == "web" and app.get("url"):
            from nightskill.drivers.bundled_pages import local_url

            app["url"] = local_url(app["url"])  # the example todo app outside Compose: served from here
        session = app.pop("storage_state", None)
        account, reload = str(app.pop("account_profile", "") or ""), bool(app.pop("reload", False))
        if session is None and app.get("name") == self.app.get("name"):
            session = self._session  # a hard reset of the same app keeps the login it has (agents/login.py)
        same_app = app.get("name") == self.app.get("name") and app.get("url") == self.app.get("url")
        keep = keep and app.get("name") == self.app.get("name") and session == self._session
        in_place = same_app and session == self._session and not reload
        if session != self._session:
            self._session, self._session_added = session, False
        self.app = app
        self.human_mouse = _mouse_mode(self._human_mouse_arg)
        if self._pw is None:
            self._pw = await async_playwright().start()
        if self._browser is not None and not self._browser.is_connected():
            # The browser crashed or was closed under us: start a new one instead of failing every launch.
            self._browser = self._context = self.page = None
        if self.cdp_url:
            if self._browser is None:
                self._browser = await self._pw.chromium.connect_over_cdp(self.cdp_url)
                contexts = self._browser.contexts
                self._context = contexts[0] if contexts else await self._browser.new_context()
            await self._new_page()
            return
        if not self.profile_dir and self._context is None and self._browser is None and app.get("kind", "web") == "web":
            profile_for = _accounts("profile_for")
            # You signed in to this site in nightskill's window (learn --account): its kept profile, as you.
            if acct := self._sent_profile(account, app.get("url", "")) or (profile_for and profile_for(app.get("url", ""))):
                self.profile_dir = str(acct)
                self.account_profile = True
        if self.profile_dir and not self.account_profile:
            is_account_profile = _accounts("is_account_profile")
            # learn --lite --account hands the profile over in NIGHTSKILL_BROWSER_PROFILE_DIR: still yours.
            self.account_profile = bool(is_account_profile and is_account_profile(self.profile_dir))
        if in_place and self.account_profile and await self._still_there():
            # Your own account: loading the site again resets nothing, it only makes a messenger sync once more. A
            # tool call goes on with the page as it is; a run or a test starts from its first screen.
            if not keep:
                await self._first_screen()
            return
        if self.profile_dir:
            if self._context is None:
                _trust_environment_cas()
                args = self._launch_args()
                if self.headless and "channel" not in args:
                    args["channel"] = "chromium"  # the full browser, not the headless shell (see _launch_browser)
                try:
                    self._context = await self._pw.chromium.launch_persistent_context(
                        self.profile_dir, headless=self.headless, **args, **self._context_args())
                except Exception as exc:
                    if IN_USE_RX.search(str(exc)):
                        raise RuntimeError(f"nightskill's window for {urlparse(app.get('url', '')).hostname} is open in "
                                           "another nightskill (a learning run, or a `nightskill daemon` in a terminal): "
                                           "let it end or stop it, then try again") from exc
                    if args.pop("channel", None) != "chromium":
                        raise
                    self._context = await self._pw.chromium.launch_persistent_context(
                        self.profile_dir, headless=self.headless, **args, **self._context_args())
                self._context.on("close", self._window_closed)
                await self._add_context_scripts()
            if self._session and not self._session_added:
                # A kept profile has its own cookies: the saved session's are added on top, once.
                await self._context.add_cookies(self._session.get("cookies", []))
                self._session_added = True
            await self._new_page()
            return
        if self._browser is None:
            _trust_environment_cas()
            self._browser = await self._launch_browser()
        await self._new_page(keep=keep)

    def _sent_profile(self, path: str, url: str) -> Path | None:
        """The signed-in window a learned tool sent with its launch: only a folder nightskill keeps for this very site
        (<data dir>/accounts/<site>/browser), made when the app was never signed in to here."""
        if not path:
            return None
        p, host = Path(path), (urlparse(url).hostname or "").lower()
        site = p.parent.name
        if p.name != "browser" or p.parent.parent.name != "accounts" or not (host == site or host.endswith(f".{site}")):
            return None
        p.mkdir(parents=True, exist_ok=True)
        for d in (p.parent.parent, p.parent, p):
            os.chmod(d, 0o700)
        return p

    def _window_closed(self, context: Any) -> None:
        if context is self._context:  # you closed the window: the next launch opens it again
            self._context = self.page = None
            self._openers = []

    @property
    def is_open(self) -> bool:
        return self.page is not None and not self.page.is_closed()

    async def _still_there(self) -> bool:
        """The app's page is open, loaded and answering, on the app's own site."""
        if not self.is_open or self.load_error or (self.http_status or 200) >= 400:
            return False
        if urlparse(self.page.url).netloc != urlparse(self.app["url"]).netloc:
            return False
        try:
            return bool(await asyncio.wait_for(self.page.evaluate("() => !!document.body"), 3))
        except Exception:  # noqa: BLE001 - a page that hangs or crashed is loaded again
            return False

    async def _first_screen(self) -> None:
        """Back to the screen the app opens with, without loading it: Escape closes the chat, the menu, the search."""
        for popup in [w for w in (self.page, *self._openers[1:]) if self._openers]:
            if not popup.is_closed():
                await popup.close()
        if self._openers:
            self.page, self._openers = self._openers[0], []
        for _ in range(2):
            await self.page.keyboard.press("Escape")
            await self.settle()
        self._last, self._dialog_log = [], []
        if self.page.url.split("#")[0] not in (self.app["url"].split("#")[0], self._start_url.split("#")[0]):
            await self._goto(self.app["url"])

    async def _launch_browser(self) -> Any:
        args = self._launch_args()
        if self.headless and not self.channel:
            # Without a window, Playwright runs a separate, stripped build (chrome-headless-shell) that bot checks
            # tell apart. The full Chromium runs headless too: on a hard reCAPTCHA it was let through where the
            # shell never was. Fall back to the shell when only that one is installed.
            try:
                return await self._pw.chromium.launch(headless=True, channel="chromium", **args)
            except Exception as exc:  # noqa: BLE001
                get_logger = _get_logger

                get_logger(__name__).info("full_chromium_unavailable", error=str(exc).splitlines()[0][:200])
        return await self._pw.chromium.launch(headless=self.headless, **args)

    def _launch_args(self) -> dict[str, Any]:
        w, h = self.screen
        out = window_launch_args([f"--window-size={w},{h}", "--window-position=0,0", "--disable-infobars"])
        if self.channel:
            out["channel"] = self.channel  # chrome, msedge: the installed browser, with its own network stack
        return out

    def _context_args(self) -> dict[str, Any]:
        out: dict[str, Any] = {}
        if self.record_video_dir:
            out = {"record_video_dir": self.record_video_dir, "record_video_size": {"width": self.screen[0], "height": self.screen[1]}}
        if self.headless:
            out["viewport"] = {"width": self.screen[0], "height": self.screen[1]}
        else:
            out["no_viewport"] = True
        return out

    async def _add_context_scripts(self) -> None:
        await self._context.add_init_script(MUTATION_JS)
        if self.record_video_dir:
            await self._context.add_init_script(CURSOR_JS)
        if not self.account_profile:
            # Your own signed-in window is a real browser: it has nothing to hide, and the site's own scripts run
            # exactly as in the window you signed in from.
            await self._context.add_init_script(STEALTH_JS)

    @property
    def shared_context(self) -> bool:
        """The context outlives a page: a kept profile, or someone's own browser. Never closed to reset."""
        return bool(self.cdp_url or self.profile_dir)

    async def _new_page(self, keep: bool = False) -> None:
        # keep: the app's browser goes on, with its cookies and local storage, when it is still open.
        keep = keep and self._context is not None and self.page is not None and not self.page.is_closed()
        if self._openers:
            # Popups the app opened go with the page that opened them.
            for popup in [self.page, *self._openers[1:]]:
                if popup is not None and not popup.is_closed():
                    await popup.close()
            self.page, self._openers = self._openers[0], []
        if self.shared_context or keep:
            # Keep the profile (cookies, logins): only the agent's own tab is replaced.
            blank = [p for p in self._context.pages if p.url == "about:blank"] if self.profile_dir else []
            if self.page is None and blank:
                self.page = blank[0]  # the empty tab a kept profile opens with: use it, not a second window
            else:
                old = self.page
                # The new tab first: closing the last tab of a kept profile closes its window, and then no new
                # tab opens ("Failed to open a new tab").
                self.page = await self._context.new_page()
                if old is not None and not old.is_closed():
                    await old.close()
            if self.cdp_url:
                # Someone's own Chrome: scripts go on the agent's tab only, never on their other tabs. It is a real
                # browser, so it has no automation traces to hide.
                await self.page.add_init_script(MUTATION_JS)
        else:
            if self._context is not None:
                await self._context.close()
            args = self._context_args()
            if self._session:
                args["storage_state"] = self._session  # cookies and local storage: the site knows you
            self._context = await self._browser.new_context(**args)
            await self._add_context_scripts()
            self.page = await self._context.new_page()
        self._requests = {}
        self._watch(self.page)
        self._dialog_log = []
        self.cert_chain: list[str] = []  # the certificates (base64 DER) the browser got for the last page
        try:
            cdp = await self._context.new_cdp_session(self.page)
            cdp.on("Security.visibleSecurityStateChanged", self._security_state)
            await cdp.send("Security.enable")
        except Exception:  # noqa: BLE001 - not Chromium: the access agent checks the site itself
            pass
        self._last = []  # element ids belong to the page that was snapshotted
        self._mouse = None
        await self._goto(self.app["url"])
        self._start_url = self.page.url  # where the site took us ("/mail/u/0/")

    def _watch(self, page: Any) -> None:
        page.on("request", self._request_started)
        page.on("requestfinished", self._request_ended)
        page.on("requestfailed", self._request_ended)
        page.on("response", self._response)
        page.on("dialog", self._on_dialog)
        page.on("popup", self._on_popup)

    def _on_popup(self, popup: Any) -> None:
        """The app opened a window (window.open, a link to a new window): a person looks at it, so the agent
        does too. When it closes (its Close button, window.close()), the agent is back in the window under it."""
        if self.page is None or popup is self.page or popup.is_closed():
            return
        self._openers.append(self.page)
        self.page = popup
        self._requests = {}
        self._watch(popup)
        self._last = []
        self._mouse = None
        popup.on("close", lambda _p=None, gone=popup: self._popup_closed(gone))

    def _popup_closed(self, popup: Any) -> None:
        if popup is self.page and self._openers:
            self.page = self._openers.pop()
            self._requests, self._last, self._mouse = {}, [], None
        elif popup in self._openers:
            self._openers.remove(popup)

    async def _live(self) -> None:
        """A popup that closed itself before its close event came (or a window the app closed under the agent)
        leaves self.page closed: every later step would fail with "Target page ... has been closed". Go back
        to the newest window still open, or open the app again."""
        if self.page is None or not self.page.is_closed():
            return
        while self._openers:
            page = self._openers.pop()
            if not page.is_closed():
                self.page, self._requests, self._last, self._mouse = page, {}, [], None
                return
        if self._context is not None:
            try:
                self.page = await self._context.new_page()
            except Exception:  # noqa: BLE001 - the context is gone too: start over
                await self._new_page()
                return
            self._requests, self._last, self._mouse = {}, [], None
            self._watch(self.page)
            await self._goto(self.app["url"])

    async def _on_dialog(self, dialog: Any) -> None:
        """alert(), confirm(), prompt(): Playwright would dismiss each one, so a "Save this line?" confirm never
        saved and an alert's message was lost. Alerts are read and closed. A confirm is answered OK unless it asks
        for something dangerous (delete, send, pay...), which is answered Cancel unless the action that brought it up
        was meant to do just that (Action.confirm). A prompt is cancelled: there is
        nothing to type into it that the agent chose."""
        kind, text = dialog.type, " ".join((dialog.message or "").split())[:200]
        try:
            from nightskill.agents.safety import is_hard_danger
        except ImportError:  # the sandbox image has the drivers only
            def is_hard_danger(_: str) -> bool:
                return bool(CONFIRM_DANGER_RX.search(text))
        risky = is_hard_danger(text) or bool(CONFIRM_NO_RX.search(text)) or bool(CONFIRM_DANGER_RX.search(text))
        accept = kind in ("alert", "beforeunload") or (kind == "confirm" and (self._confirm or not risky))
        try:
            await (dialog.accept() if accept else dialog.dismiss())
        except Exception:  # noqa: BLE001 - the page went away with its dialog
            return
        answer = {"alert": "closed", "beforeunload": "left the page"}.get(kind, "OK" if accept else "Cancel")
        self._dialog_log.append(f"browser {kind}: \"{text}\" ({answer})")

    async def _goto(self, url: str) -> None:
        """Open url. A page that fails to load (a certificate the browser refuses, a proxy error) is not an
        exception here: the browser shows its error page, and `load_error` says why, so the access agent
        (agents/access.py) can see the problem and fix it."""
        self.load_error, self.http_status = "", None
        try:
            await self.page.goto(url, wait_until="domcontentloaded")
        except Exception as exc:  # noqa: BLE001
            if "net::" not in str(exc) and "Timeout" not in type(exc).__name__:
                raise
            self.load_error = str(exc).splitlines()[0][:300]
        await self.settle()

    def _security_state(self, event: dict[str, Any]) -> None:
        cert = ((event.get("visibleSecurityState") or {}).get("certificateSecurityState") or {}).get("certificate")
        if cert:
            self.cert_chain = list(cert)

    def _response(self, response: Any) -> None:
        try:
            if response.request.is_navigation_request() and response.frame == self.page.main_frame:
                self.http_status = response.status
        except Exception:  # noqa: BLE001 - a response of a page that is already gone
            return

    def _request_started(self, request: Any) -> None:
        import time

        if request.resource_type in WAITED_FOR:
            self._requests[request] = time.monotonic()

    def _request_ended(self, request: Any) -> None:
        self._requests.pop(request, None)
        if self._traffic is not None and request.method == "GET" and request.resource_type in ("xhr", "fetch"):
            import asyncio

            self._traffic.append(asyncio.ensure_future(self._data_of(request)))
            del self._traffic[:-TRAFFIC_KEPT]

    async def _data_of(self, request: Any) -> dict[str, Any] | None:
        """What a data request of the page brought, when it is JSON. The page asked for it, so nothing is asked twice."""
        try:
            response = await request.response()
            if response is None or response.status != 200 or "json" not in (response.headers.get("content-type") or ""):
                return None
            body = await response.body()
            return {"url": request.url, "body": body.decode("utf-8", "replace")} if len(body) <= FETCH_MAX else None
        except Exception:  # noqa: BLE001 - the page went on, and its body with it
            return None

    def watch_ticks(self, on: bool) -> None:
        """Notes how each check box was before it is clicked, so that learning can put it back (generation/cleanup.py)."""
        self._ticks = (self._ticks or {}) if on else None

    def ticks(self) -> list[dict[str, Any]]:
        return list((self._ticks or {}).values())

    async def _note_tick(self, loc: Any, known: Element) -> None:
        """Only the first click on a box counts: before it, the box was as its owner left it."""
        if self._ticks is None or known.role not in ("checkbox", "switch"):
            return
        row = " ".join(str(known.attrs.get("context") or "").split())
        key = (known.role, known.name or "", row)
        if key not in self._ticks:
            try:
                on = await loc.evaluate("e => e.checked === true || e.getAttribute('aria-checked') === 'true'", timeout=2000)
            except Exception:  # noqa: BLE001 - as the last look at the page had it
                on = "checked" in known.states
            self._ticks[key] = {"url": self.page.url, "role": known.role, "name": known.name or "", "row": row, "on": bool(on)}

    def record(self, on: bool) -> None:
        """Keeps the page's data requests from now on, in memory only (generation/direct.py)."""
        self._traffic = [] if on else None

    async def traffic(self) -> dict[str, Any]:
        """The data requests since `record`, oldest first, and all the text of the page they were for."""
        import asyncio

        found = await asyncio.gather(*(self._traffic or []))
        text = await self.page.evaluate("() => document.body ? document.body.innerText : ''")
        return {"requests": [r for r in found if r], "text": text[:500_000]}

    async def fetch(self, url: str) -> dict[str, Any]:
        """A data address of the site, read with the browser's sign-in and without touching its page."""
        r = await self._context.request.get(url, headers={"accept": "application/json"}, max_redirects=0, timeout=8000)
        body = await r.body()
        return {"status": r.status, "body": body.decode("utf-8", "replace") if len(body) <= FETCH_MAX else ""}

    async def settle(self, max_s: float = SETTLE_MAX_S) -> float:
        """Waits until the page is done reacting: no request of the page open (long polls aside) and the DOM
        quiet for SETTLE_QUIET_MS. Returns the seconds waited. A page that never calms down costs max_s.
        One that says it is loading is waited for longer: OpenStreetMap's route was read as "Loading...", without its
        distance. A sign that never goes away is waited for once."""
        import asyncio
        import time

        start = time.monotonic()
        await asyncio.sleep(0.05)  # let a click start its navigation or its request
        while time.monotonic() - start < max_s:
            now = time.monotonic()
            busy = any(now - t < SETTLE_IGNORE_REQUEST_S for t in self._requests.values())
            try:
                quiet_ms = await self.page.evaluate(QUIET_FOR_JS)
            except Exception:  # noqa: BLE001  (the page is navigating: the context is gone for a moment)
                quiet_ms = 0
            if not busy and quiet_ms >= SETTLE_QUIET_MS:
                break
            await asyncio.sleep(0.1)
        while sign := await self._loading_sign():
            if time.monotonic() - start > LOADING_MAX_S:
                self._endless.add(sign)
                break
            await asyncio.sleep(0.15)
        return time.monotonic() - start

    async def _loading_sign(self) -> str:
        try:
            sign = await self.page.evaluate(LOADING_JS)
        except Exception:  # noqa: BLE001 - navigating, or a page that does not run scripts
            return ""
        if not sign:
            self._endless.clear()  # it did go away: a slow answer, and the next one is waited for again
        return "" if sign in self._endless else sign

    async def reset(self, hard: bool = False) -> None:
        if hard and self.profile_dir and self._context is not None:
            await self._context.close()  # the profile stays on disk
            self._context = self.page = None
            await self.launch(self.app)
            return
        if hard and self._browser is not None and not self.cdp_url:
            await self._browser.close()
            self._browser = None
            await self.launch(self.app)
            return
        # A fresh context clears cookies and localStorage; a kept profile or your own browser keeps them.
        await self._new_page()

    async def close(self) -> None:
        # The daemon keeps this driver after close() and launches the next web app with it: forget the
        # closed browser, or that launch reuses it and fails with TargetClosedError.
        if self.cdp_url:
            # Someone's own browser: close the agent's tab and disconnect, never the browser.
            if self.page is not None and not self.page.is_closed():
                await self.page.close()
        elif self.profile_dir:
            if self._context is not None:
                await self._context.close()  # writes the profile (and a recording)
        else:
            if self._context is not None and self.record_video_dir:
                await self._context.close()  # a recording is written when its context closes
            if self._browser is not None:
                await self._browser.close()
        if self._pw is not None:
            await self._pw.stop()
        self._pw = self._browser = self._context = self.page = None
        self._last = []
        if self.account_profile:  # the next app has its own window, or none
            self.profile_dir, self.account_profile = self._given_profile, False

    async def snapshot(self) -> Snapshot:
        snap = Snapshot(app=self.app.get("name", ""), driver=self.name, screen=self.screen, platform="web")
        if self.page is None:
            snap.error = "browser not launched"
            return snap
        await self._live()
        try:
            data = await self.page.evaluate(SNAPSHOT_JS, {"prefix": "e"})
        except Exception as exc:  # noqa: BLE001
            snap.error = f"snapshot failed: {exc}"
            return snap
        title = data.get("title") or data.get("url", "")
        if self._openers:
            title = f"Popup window: {title}"  # a window the app opened over its own (closing it goes back)
        snap.window_title = title
        snap.url = data.get("url", "")
        snap.human_check = data.get("human") or ""
        snap.windows = [snap.window_title]
        elements = [dict(e) for e in data["elements"]]
        texts, tables = list(data.get("texts", [])), list(data.get("tables", []))
        messages = list(data.get("messages", []))
        # The app's own frames (a frameset with a menu frame and a content frame, an iframe of the same site):
        # their controls are on the screen like any other, so they are in the snapshot too.
        self._frames = {"e": self.page.main_frame}
        for i, (frame, box, name) in enumerate(await self._app_frames(), start=1):
            prefix = f"f{i}e"
            try:
                fd = await frame.evaluate(SNAPSHOT_JS, {"prefix": prefix, "ox": data["ox"] + box["x"], "oy": data["oy"] + box["y"]})
            except Exception:  # noqa: BLE001 - a frame that is navigating or gone
                continue
            self._frames[prefix] = frame
            snap.frames.append(frame.url)
            for e in fd["elements"]:
                e = dict(e)
                e["attrs"] = {**e.get("attrs", {}), "frame": name}
                elements.append(e)
            texts += [t for t in fd.get("texts", []) if t not in texts]
            tables += fd.get("tables", [])
            messages += [m for m in fd.get("messages", []) if m not in messages]
            if fd.get("title") and not data["elements"]:
                snap.windows.append(fd["title"])
        # What the app said in a browser dialog (alert, confirm) since the last look, and what was answered.
        messages += self._dialog_log
        self._dialog_log = []
        snap.elements = mark_repeats([Element(window=snap.window_title, **e) for e in elements])
        snap.texts = texts[:60]
        snap.tables = tables[:5]
        snap.messages = messages[:12]
        self._last = snap.elements
        return snap

    async def _history(self, direction: str) -> None:
        """Back or forward. In a frameset only a frame navigates and the page's own load never comes: go there
        through the page's history and let settle() wait for the frame, instead of waiting for the page."""
        page = self.page
        if self._frames and len(self._frames) > 1:
            # A page that answered a form (a WebForms postback) cannot be shown again without sending the form
            # once more: the frame shows the browser's error page instead. Go one step further, at most a few.
            for _ in range(4):
                await page.evaluate("d => d === 'back' ? history.back() : history.forward()", direction)
                await asyncio.sleep(0.6)
                if not any(f.url.startswith("chrome-error://") for f in page.frames):
                    break
            return
        try:
            await (page.go_back if direction == "back" else page.go_forward)(wait_until="commit", timeout=8000)
        except Exception:  # noqa: BLE001 - nothing to go back to, or the page answered slowly: settle() waits
            pass

    async def _app_frames(self) -> list[tuple[Any, dict[str, float], str]]:
        """The visible frames of the page that belong to the app (same origin), with their box on the page."""
        from urllib.parse import urlparse

        page = self.page
        origin = urlparse(page.url)
        out = []
        for frame in page.frames:
            if frame is page.main_frame or frame.is_detached():
                continue
            u = urlparse(frame.url)
            if (u.scheme, u.netloc) != (origin.scheme, origin.netloc):
                continue  # an ad, a video, a CAPTCHA widget: not the app
            try:
                owner = await frame.frame_element()
                box = await owner.bounding_box()
            except Exception:  # noqa: BLE001
                continue
            if not box or box["width"] < 2 or box["height"] < 2:
                continue
            out.append((frame, box, frame.name or u.path))
        return out

    def _scope(self, element_id: str) -> Any:
        """The frame an element of the last snapshot is in."""
        m = re.match(r"^(f\d+e)\d+$", element_id or "")
        return self._frames.get(m.group(1), self.page.main_frame) if m else self.page.main_frame

    def _scopes(self) -> list[Any]:
        """Where to look for a control: the page, then the app's frames of the last snapshot."""
        frames = [f for k, f in self._frames.items() if k != "e" and not f.is_detached()]
        return [self.page.main_frame, *frames]

    async def _locator(self, action: Action) -> tuple[Any, Element | None]:
        """Stable selector, then ARIA role + name, then the id of the last snapshot."""
        sel = action.selector or {}
        if not self._last:
            await self.snapshot()
        css = sel.get("css")
        if css:
            for scope in self._scopes():
                loc = scope.locator(css)
                found = await loc.count()
                if found == 1:
                    return loc, next((e for e in self._last if e.attrs.get("css") == css), None)
                if css.startswith("a[href="):  # two links to the same page (the menu's and the list's own): either will do
                    for n in range(min(found, 5)):
                        if await loc.nth(n).is_visible():
                            return loc.nth(n), None
        el = await self._resolve(action)
        if el is not None:
            loc = self._scope(el.id).locator(f'[data-ns-id="{el.id}"]')
            if await loc.count() == 0 and not sel:
                return None, None  # that very control is gone, and its id may be another one's by now
            if await loc.count() == 0:  # the page re-rendered since the snapshot: tag the elements again
                await self.snapshot()
                el = await self._resolve(action)
                loc = self._scope(el.id).locator(f'[data-ns-id="{el.id}"]') if el is not None else None
            if loc is not None and el is not None:
                return loc, el
        role, name = sel.get("role"), sel.get("name")
        for scope in self._scopes():
            if role in ARIA_ROLES and name:
                loc = scope.get_by_role(role, name=name, exact=True)
                if await loc.count() == 1:
                    return loc, None
            if name:
                # Snapshots list what is in view; a control below the fold (a long form's Save button) is still on
                # the page. A control named by its name attribute ("_save") or its title is found by that.
                quoted = json.dumps(str(name))
                for query in (f"[name={quoted}]", f"[title={quoted}]"):
                    loc = scope.locator(query)
                    if await loc.count() == 1:
                        return loc, None
        return None, None

    def _not_found(self, action: Action) -> str:
        """Name what was looked for and what the page offers instead, so a caller can correct the step."""
        sel = action.selector or {}
        want = f"{sel.get('role') or 'element'} {sel.get('name')!r}" if sel.get("name") else "the element"
        words = {w for w in re.findall(r"\w{3,}", str(sel.get("name") or "").lower())}
        near = [f"{e.role} {e.name!r}" for e in self._last if e.name and e.role == sel.get("role")
                and words & set(re.findall(r"\w{3,}", e.name.lower()))][:6]
        if not near:
            near = [f"{e.role} {e.name!r}" for e in self._last if e.name and e.role == sel.get("role")][:6]
        hint = f"; similar controls here: {', '.join(near)}" if near else ""
        return f"element not found in the current page: {want}{hint}"

    async def _resolve(self, action: Action) -> Element | None:
        el = resolve_selector(self._last, action.selector or {}) if action.selector else None
        if el is None and action.element_id and not (action.selector or {}).get("entry"):
            el = next((e for e in self._last if e.id == action.element_id), None)
        if el is None and action.selector:
            await self.snapshot()
            el = resolve_selector(self._last, action.selector)
        return el

    async def act(self, action: Action) -> ActionResult:
        self._confirm, self._closed_popups = action.confirm, []
        if self.page is not None:
            await self._live()
        page = self.page
        if why := account_refusal(self, action):
            return ActionResult(ok=False, error=why)
        try:
            if self.app.get("no_login") and action.kind == "key" and any(
                    k.lower() in ("return", "enter", "kp_enter") for k in (action.keys or "").split()):
                from nightskill.drivers import login_dom

                if await login_dom.guarded(self):
                    return ActionResult(ok=False, error=NO_LOGIN)
            if action.kind == "key":
                for combo in (action.keys or "").split():
                    history = HISTORY_KEYS.get(combo.lower())
                    if history:  # the browser's back and forward, also when a text field has the focus
                        await self._history(history)
                        continue
                    await page.keyboard.press(_pw_key(combo))
                waited = await self.settle()  # Return in a search box, alt+Left: the page changes after the key
                return ActionResult(ok=True, waited=waited)
            if action.kind == "click_xy":
                await self._click_at(*self._to_viewport(action.x or 0, action.y or 0))
                await self.settle()
                return ActionResult(ok=True, point=(action.x or 0, action.y or 0))
            if action.kind == "type" and not action.selector and not action.element_id and action.x is not None:
                await self._click_at(*self._to_viewport(action.x, action.y or 0))
                await page.keyboard.type(action.text or "", delay=25)
                return ActionResult(ok=True, point=(action.x, action.y or 0))
            if action.kind == "wait":
                await page.wait_for_timeout(min(float(action.text or 1), 5) * 1000)
                return ActionResult(ok=True)
            if action.kind == "scroll":
                await self._wheel(120 * (action.delta or 3))
                return ActionResult(ok=True)
            if action.kind == "navigate":
                return await self._navigate(action.text or "")
            loc, el = await self._locator(action)
            deadline = time.monotonic() + FIND_WAIT_S
            while loc is None and action.selector and time.monotonic() < deadline:
                # A page still rendering (a list that loads after the frame): look again on a fresh snapshot.
                await page.wait_for_timeout(400)
                await self.snapshot()
                loc, el = await self._locator(action)
            if loc is None and await self.close_announcement():
                await self.snapshot()
                loc, el = await self._locator(action)
            if loc is None:
                return ActionResult(ok=False, error="; ".join([self._not_found(action), *self._closed_popups]))
            sel = action.selector or {}
            # Found by its selector but not in the snapshot: judged by what the selector says it is.
            known = el or Element(id="", role=sel.get("role") or "", name=sel.get("name") or "",
                                  attrs={"css": sel["css"]} if sel.get("css") else {})
            if why := account_refusal(self, action, known):
                return ActionResult(ok=False, error=why, target=el)
            if el is not None and el.attrs.get("external") and action.kind in ("click", "double_click") \
                    and not self.app.get("allow_external_links"):
                return ActionResult(ok=False, error=f"link leaves the app ({el.attrs.get('href')}): not followed", target=el)
            role = el.role if el is not None else (action.selector or {}).get("role")
            if action.kind == "type" and role and role not in TEXT_ROLES:
                what = el.label() if el is not None else f"{role} '{(action.selector or {}).get('name', '')}'"
                return ActionResult(ok=False, error=f"{what} is not a text field: click it, or type into a textbox", target=el)
            if self.app.get("no_login") and action.kind == "click" and role in ("button", "link"):
                from nightskill.drivers import login_dom

                if await login_dom.guarded(self, loc):
                    return ActionResult(ok=False, error=NO_LOGIN, target=el)
            if action.kind == "upload":
                if why := await self._upload(loc, action.text or ""):
                    return ActionResult(ok=False, error=why, target=el)
            elif action.kind == "click" or action.kind == "focus":
                if action.kind == "click":
                    await self._note_tick(loc, known)
                await self._click(loc)
            elif action.kind == "double_click":
                await self._click(loc, count=2)
            elif action.kind == "drag":
                await loc.scroll_into_view_if_needed(timeout=4000)
                box = await loc.bounding_box()
                if box is None:
                    return ActionResult(ok=False, error="the element has no box to drag in", target=el)
                x1, y1, x2, y2 = drag_points((box["x"], box["y"], box["width"], box["height"]), action.text)
                await self._drag((x1, y1), (x2, y2))
            elif action.kind == "type":
                await self._click(loc)
                if action.clear:
                    try:
                        await loc.fill("", timeout=2000)
                    except Exception:  # noqa: BLE001
                        # A code editor or a custom widget (role=textbox on a div) cannot be filled: clear it the way a person would.
                        await page.keyboard.press("Control+A")
                        await page.keyboard.press("Backspace")
                await page.keyboard.type(action.text or "", delay=25)
            elif action.kind == "select":
                if await loc.evaluate("e => e.tagName") == "SELECT":
                    await loc.select_option(label=action.text, timeout=4000)
                else:
                    await self._pick_option(loc, action.text or "")
            waited = await self.settle()  # the page is quiet: a tool needs no pause of its own after this
            return ActionResult(ok=True, target=el, point=el.center if el is not None else None, waited=waited,
                                note="; ".join([*self._dialog_log, *self._closed_popups]) or None)  # what the browser asked, and the answer
        except in_the_way.InTheWay as exc:
            return ActionResult(ok=False, error=str(exc))
        except Exception as exc:  # noqa: BLE001
            if action.kind == "click" and page is not None and page.is_closed() and "closed" in str(exc):
                # A Close button that closed its own window (window.close()) while the click was finishing:
                # the click did its job, and the agent is back in the window under it.
                return ActionResult(ok=True)
            return ActionResult(ok=False, error=_short_error(exc))

    async def _upload(self, loc: Any, path: str) -> str | None:
        """Gives a file to a control that asks for one: the file field itself, its label, or a button that opens the
        browser's file chooser. No window of the system opens. Returns why it could not."""
        file, why = upload_file(path)
        if why:
            return why
        own = (await loc.evaluate_handle(
            "e => e.tagName === 'INPUT' && e.type === 'file' ? e : e.control && e.control.type === 'file' ? e.control : null")).as_element()
        if own is not None:
            await own.set_input_files(file)
            return None
        from playwright.async_api import TimeoutError as NoChooser

        try:
            async with self.page.expect_file_chooser(timeout=4000) as asked:
                await self._click(loc)
            await (await asked.value).set_files(file)
        except NoChooser:
            return "it asks for no file: no file chooser opened after the click"
        return None

    async def _click(self, loc: Any, count: int = 1) -> None:
        """A click, also when a notification (a toast in an aria-live region) has slid over the control: the
        notification is not in the way for a person, who would click next to it. An announcement over the page is
        closed and a loading screen waited for (in_the_way.py); a popup that asks something still blocks.
        A control in a closed <details> (a filter group that a click on its title folded) is unfolded first:
        it is one click away for a person, and the tool should not depend on whether the group starts open."""
        try:
            await loc.evaluate(OPEN_DETAILS, timeout=2000)
        except Exception:  # noqa: BLE001
            pass
        try:
            await self._click_locator(loc, count=count)
        except Exception as exc:  # noqa: BLE001
            if "intercepts pointer events" not in str(exc):
                raise
            if await loc.evaluate(NOTIFICATION_ON_TOP):
                await loc.dispatch_event("dblclick" if count == 2 else "click")
            elif await self._make_way(loc):
                await self._click_locator(loc, count=count)

    async def _make_way(self, loc: Any) -> bool:
        """Clears what lies over a control. False when the control has the focus instead of needing a click."""
        until, popups = time.monotonic() + in_the_way.COVER_WAIT_S, 0
        while True:
            over = await loc.evaluate(in_the_way.COVER_JS, timeout=4000)
            if over["kind"] in ("free", "other"):  # gone by now, or nothing to remove: the click says what it is
                return True
            if over["kind"] == "field":
                await loc.focus(timeout=2000)
                return False
            if over["kind"] == "popup":
                popups += 1
                if popups > in_the_way.MAX_POPUPS:
                    raise in_the_way.InTheWay(in_the_way.left_alone(over))
                await self._close_popup(over)
            elif time.monotonic() > until:
                raise in_the_way.InTheWay(f"the page is covered by \"{in_the_way.title(over) or 'something without text'}\", "
                                          f"still after {in_the_way.COVER_WAIT_S:.0f} s")
            await self.page.wait_for_timeout(300)

    async def _close_popup(self, popup: dict[str, Any]) -> None:
        button, why = in_the_way.way_out(popup)
        if button is None:
            raise in_the_way.InTheWay(in_the_way.left_alone(popup, why))
        for scope in self._scopes():
            loc = scope.locator(f'[data-ns-way="{button}"]')
            if await loc.count() == 1:
                await self._click_locator(loc)
                self._closed_popups.append(f"closed a popup that was in the way: \"{in_the_way.title(popup)}\" "
                                           f"('{popup['buttons'][button]}')")
                return

    async def close_announcement(self) -> bool:
        """Closes a popup over the middle of the page, when that decides nothing. For a control that is not found: what
        a popup covers is not on the screen."""
        try:
            over = await self.page.evaluate(in_the_way.COVER_JS, None)
            if over["kind"] != "popup" or in_the_way.way_out(over)[0] is None:
                return False
            await self._close_popup(over)
            await self.settle()
            return True
        except Exception:  # noqa: BLE001 - the control stays not found, which is what the caller reports
            return False

    # The mouse (drivers/human_mouse.py) ------------------------------------------------------------------------

    async def _hand(self, force: bool = False) -> bool:
        """Whether this action moves the mouse like a person. auto: where something may be watching how the
        visitor moves (a bot detection script or cookie seen on this site, during this run), where the browser
        is someone's saved login, and for CAPTCHAs (force). Elsewhere the mouse goes straight, which is faster."""
        if self.human_mouse == "off":
            return False
        if self.human_mouse == "always" or force or self._session:
            return True
        from urllib.parse import urlparse

        from nightskill.drivers import human_mouse

        url = self.page.url
        host = urlparse(url).hostname or ""
        if host in self._watched:
            return True
        if url != self._looked_at:
            self._looked_at = url
            try:
                seen = list(await self.page.evaluate(human_mouse.WATCH_JS))
                cookies = await self._context.cookies(url) if url.startswith("http") else []
                seen += [w for w in human_mouse.watchers_in([c["name"] for c in cookies]) if w not in seen]
            except Exception:  # noqa: BLE001 - a page that is navigating: look again at the next action
                self._looked_at, seen = "", []
            if seen:
                self._watched[host] = seen
                get_logger = _get_logger

                get_logger(__name__).info("human_mouse_on", host=host, watchers=seen)
                return True
        return False

    async def _move_to(self, x: float, y: float, size: float = 40.0, hand: bool = True, straight: bool = False) -> None:
        """Moves the mouse to (x, y) in viewport pixels: along a person's path, or straight there."""
        import asyncio

        from nightskill.drivers import human_mouse

        if not hand:
            await self.page.mouse.move(x, y)
            self._mouse = (x, y)
            return
        if self._mouse is None:
            # The hand was somewhere on the page already: not on the top left pixel where a new page puts it.
            import random

            w, h = self.screen
            self._mouse = (random.uniform(0.3, 0.7) * w, random.uniform(0.3, 0.7) * h)
            await self.page.mouse.move(*self._mouse)
        for px, py, pause in human_mouse.path(self._mouse, (x, y), size, straight=straight):
            if pause:
                await asyncio.sleep(pause)
            await self.page.mouse.move(px, py)
        self._mouse = (x, y)

    async def _click_at(self, x: float, y: float, count: int = 1, size: float = 40.0, force: bool = False) -> None:
        import asyncio

        from nightskill.drivers import human_mouse

        if not await self._hand(force):
            await self.page.mouse.click(x, y, click_count=count)
            self._mouse = (x, y)
            return
        await self._move_to(x, y, size)
        await asyncio.sleep(human_mouse.think_s())
        for i in range(1, count + 1):
            await self.page.mouse.down(click_count=i)
            await asyncio.sleep(human_mouse.press_s())
            await self.page.mouse.up(click_count=i)
            if i < count:
                await asyncio.sleep(human_mouse.press_s())

    async def _click_locator(self, loc: Any, count: int = 1, force: bool = False) -> None:
        """Clicks an element. With the person's mouse: the hand travels to a spot on it first, then Playwright
        clicks that same spot, so its checks (visible, enabled, not covered) still hold and the mouse does not jump."""
        import asyncio

        from nightskill.drivers import human_mouse

        if not await self._hand(force):
            await (loc.dblclick(timeout=4000) if count == 2 else loc.click(timeout=4000))
            return
        await loc.scroll_into_view_if_needed(timeout=4000)
        box = await loc.bounding_box(timeout=4000)
        if box is None or box["width"] < 1 or box["height"] < 1:
            await (loc.dblclick(timeout=4000) if count == 2 else loc.click(timeout=4000))
            return
        x, y = human_mouse.point_in((box["x"], box["y"], box["width"], box["height"]))
        await self._move_to(x, y, min(box["width"], box["height"]), straight=await self._in_hover_menu(loc, box))
        await asyncio.sleep(human_mouse.think_s())
        pos = {"x": x - box["x"], "y": y - box["y"]}
        delay = int(human_mouse.press_s() * 1000)
        if count == 2:
            await loc.dblclick(position=pos, delay=delay, timeout=4000)
        else:
            await loc.click(position=pos, delay=delay, timeout=4000)

    async def _in_hover_menu(self, loc: Any, box: dict[str, float]) -> bool:
        """Is the mouse on a menu that opened on mouse over, or is the target inside one? Then the hand goes
        straight to it: a curve that leaves the menu closes it."""
        if self._mouse is None:
            return False
        try:
            return bool(await loc.evaluate(HOVER_MENU_JS, {"mx": self._mouse[0], "my": self._mouse[1], "bx": box["x"], "by": box["y"]}))
        except Exception:  # noqa: BLE001
            return False

    async def _drag(self, start: tuple[float, float], end: tuple[float, float]) -> None:
        hand = await self._hand()
        await self._move_to(*start, hand=hand)
        await self.page.mouse.down()
        if hand:
            await self._move_to(*end)
        else:
            await self.page.mouse.move(*end, steps=12)
            self._mouse = end
        await self.page.mouse.up()

    async def _wheel(self, delta_px: float) -> None:
        import asyncio

        from nightskill.drivers import human_mouse

        if not await self._hand():
            await self.page.mouse.wheel(0, delta_px)
            return
        if self._mouse is None:
            w, h = self.screen
            await self._move_to(w * 0.5, h * 0.45)
        for notch, pause in human_mouse.wheel_steps(delta_px):
            await asyncio.sleep(pause)
            await self.page.mouse.wheel(0, notch)

    async def _pick_option(self, loc: Any, text: str) -> None:
        """A combo box that is not a <select> (react-select, a searchable dropdown, a listbox button):
        open it, type to filter when it takes text, then click the option, the way a person does."""
        page = self.page
        await self._click_locator(loc)
        await page.wait_for_timeout(250)
        option = await self._option(text)
        if option is None and await loc.evaluate(
                "e => e.isContentEditable || ['INPUT','TEXTAREA'].includes(e.tagName) || !!e.querySelector('input')"):
            await page.keyboard.type(text, delay=25)
            await page.wait_for_timeout(400)
            option = await self._option(text)
        if option is None:
            shown = [t.strip() for t in await page.get_by_role("option").all_inner_texts() if t.strip()][:12]
            await page.keyboard.press("Escape")
            raise LookupError(f"no option {text!r} in the list this combo box opened"
                              + (f"; its options: {', '.join(shown)}" if shown else ""))
        await self._click_locator(option)

    async def _option(self, text: str) -> Any:
        """The visible option named text: an exact name first, then the only option that contains it."""
        for exact in (True, False):
            loc = self.page.get_by_role("option", name=text, exact=exact)
            visible = [o for o in await loc.all() if await o.is_visible()]
            if len(visible) == 1 or (exact and visible):
                return visible[0]
        return None

    async def _navigate(self, target: str) -> ActionResult:
        """Open a page of the same site (a link's href, a route). Other origins are refused."""
        from urllib.parse import urljoin, urlparse

        base = self.page.url if self.page.url.startswith(("http://", "https://")) else self.app["url"]
        # (an error page or about:blank has no host: "/search" joined to it is not a URL of the app)
        url = urljoin(base, target.strip())
        if urlparse(url).netloc != urlparse(self.app["url"]).netloc:
            return ActionResult(ok=False, error=f"{url} is not part of the app ({self.app['url']})")
        await self.page.goto(url, wait_until="domcontentloaded")
        await self.settle()
        self._last = []
        return ActionResult(ok=True)

    # Page access (agents/access.py) ---------------------------------------------------------------

    async def page_status(self) -> dict[str, Any]:
        """What the page is: address, title, HTTP status, load error, frames, its text and an overlay."""
        from nightskill.drivers.page_access import OVERLAY_JS

        if self.page is None:
            return {"url": "", "title": "", "load_error": "browser not launched", "frames": [], "text": ""}
        out: dict[str, Any] = {"url": self.page.url, "http_status": self.http_status, "load_error": self.load_error,
                               "app_url": self.app.get("url", ""), "frames": [f.url[:200] for f in self.page.frames][:12]}
        try:
            out["title"] = await self.page.title()
            out["text"] = (await self.page.evaluate("() => document.body ? document.body.innerText : ''"))[:3000]
            out["controls"] = await self.page.evaluate(
                "() => document.querySelectorAll('a[href], button, input, select, textarea, [role=button]').length")
            out["overlay"] = await self.page.evaluate(OVERLAY_JS)
        except Exception as exc:  # noqa: BLE001 - the page is navigating
            out.setdefault("title", "")
            out.setdefault("text", "")
            out["note"] = f"page busy: {type(exc).__name__}"
        return out

    async def page_screenshot(self) -> bytes:
        """The page's viewport only: its pixels are the coordinates of page_op("click_point")."""
        return await self.page.screenshot(type="png")

    async def page_op(self, op: str, **kw: Any) -> dict[str, Any]:
        """A fix for what keeps the app from showing."""
        import asyncio
        from urllib.parse import urlparse

        from nightskill.drivers.page_access import OVERLAY_JS, trust_issuer

        if op == "reload":
            await self._goto(self.app["url"] if self.page.url.startswith("chrome-error") or kw.get("home")
                             else self.page.url)
            return {"ok": not self.load_error, "load_error": self.load_error}
        if op == "wait":
            await self.page.wait_for_timeout(min(float(kw.get("seconds") or 3), 30) * 1000)
            await self.settle()
            return {"ok": True}
        if op == "trust_tls":
            site = urlparse(self.app["url"])
            host = kw.get("host") or site.hostname or ""
            import base64

            chain = [base64.b64decode(c) for c in getattr(self, "cert_chain", [])] or None
            diag = await asyncio.to_thread(trust_issuer, host, None, int(kw.get("port") or site.port or 443), chain)
            if diag.get("trusted"):
                # Chromium reads its certificate store when it starts: start it again.
                await self.reset(hard=True)
                diag["load_error"] = self.load_error
            return {"ok": bool(diag.get("trusted")) and not self.load_error, **diag}
        if op == "key":
            await self.page.keyboard.press(_pw_key(str(kw.get("keys") or "Escape")))
            await self.settle()
            return {"ok": True}
        if op == "dismiss_overlay":
            overlay = await self.page.evaluate(OVERLAY_JS)
            if not overlay or not overlay.get("buttons"):
                return {"ok": False, "error": "no overlay with a close, reject or accept button"}
            b = overlay["buttons"][0]
            await self._click_at(b["x"], b["y"])
            await self.settle()
            return {"ok": True, "clicked": b["name"]}
        if op.startswith("captcha_"):
            from nightskill.drivers import captcha_dom

            return await captcha_dom.page_op(self, op, **kw)
        if op.startswith("login_") or op == "otp_fill":
            from nightskill.drivers import login_dom

            return await login_dom.page_op(self, op, **kw)
        if op == "close_announcement":
            return {"ok": await self.close_announcement()}
        if op == "click_point":
            x, y = int(kw.get("x") or 0), int(kw.get("y") or 0)
            await self._click_at(x, y, force=bool(kw.get("human")))
            await self.settle()
            return {"ok": True, "point": [x, y]}
        return {"ok": False, "error": f"unknown page operation {op!r}"}

    def _to_viewport(self, x: int, y: int) -> tuple[int, int]:
        # Screen to viewport: the inverse of the offset used in SNAPSHOT_JS. Approximate
        # (browser chrome height), only used for vision clicks. Headless, the screen is the viewport.
        if self.viewport_only:
            return x, y
        return x, max(0, y - 80)

    async def screenshot(self) -> bytes:
        # Full screen grab so the screenshot matches what the control room shows.
        import asyncio

        if self.viewport_only:  # no screen (or not ours): the viewport is what the agent sees and clicks in
            if self.page is None:
                raise RuntimeError("browser not launched")
            return await self.page.screenshot(type="png")
        return await asyncio.to_thread(take_screenshot_png)


# Lists of long, descriptive entries (a reference, search results, a feed) are content, not controls:
# the screen is the same place whichever entries it shows, and one entry teaches what all do.
REPEAT_MIN = 3
REPEAT_NAME_LEN = 16  # menus, tabs and navigation have short names (9 to 14 characters on regex101)


OPEN_DETAILS = """el => { const own = el.closest('summary');
  for (let n = el; n; ) { const d = n.closest('details:not([open])'); if (!d) break;
    if (!(own && own.parentElement === d)) d.open = true;  // its own summary: the click itself opens it
    n = d.parentElement; } }"""


def mark_repeats(elements: list[Element]) -> list[Element]:
    """Marks the entries of a content list: siblings of one kind with long names (attrs repeat = how many)."""
    groups: dict[tuple[str, str, str], list[Element]] = {}
    for e in elements:
        parent, _, last = e.path.rpartition("/")
        groups.setdefault((parent, last.rstrip("0123456789"), e.role), []).append(e)
    for group in groups.values():
        if len(group) >= REPEAT_MIN and sum(len(e.name) for e in group) / len(group) >= REPEAT_NAME_LEN:
            for e in group:
                e.attrs["repeat"] = str(len(group))
    entries = [e for e in elements if e.attrs.get("detail")]  # rows named by their title: short names, still a list
    if len(entries) > 1:
        for e in entries:
            e.attrs["repeat"] = str(len(entries))
    return elements


def _pw_key(xdo: str) -> str:
    """xdotool key syntax (ctrl+s, Return) to Playwright (Control+s, Enter)."""
    mapping = {"ctrl": "Control", "alt": "Alt", "shift": "Shift", "super": "Meta", "return": "Enter", "esc": "Escape",
               # xdotool keysyms Playwright does not know (alt+Left failed with "Unknown key")
               "left": "ArrowLeft", "right": "ArrowRight", "up": "ArrowUp", "down": "ArrowDown",
               "prior": "PageUp", "next": "PageDown", "page_up": "PageUp", "page_down": "PageDown",
               "backspace": "Backspace", "delete": "Delete", "tab": "Tab", "space": "Space", "home": "Home", "end": "End"}
    parts = [mapping.get(p.lower(), p) for p in xdo.split("+")]
    return "+".join(parts)
