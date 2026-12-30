// Runs in every page while a person shows a task. Reports what was clicked, typed and chosen, by the names a screen reader would say.
// With WORDS.list it only says what can be used on the page and where that is, for a step that did not find its button (repair.py).
(() => {
  const WORDS = __WORDS__;
  if (window.__nsShown) return;
  window.__nsShown = !WORDS.list;
  const FIELDS = ['text', 'email', 'search', 'password', 'number', 'tel', 'url', 'date', 'time', 'month', 'week', 'datetime-local', ''];
  const top = window === window.top;
  const send = event => { try { window.__nsEvent(event); } catch { /* the page is leaving */ } };
  const tidy = text => (text || '').replace(/\s+/g, ' ').trim();
  const kind = el => (el.getAttribute('type') || '').toLowerCase();
  const isField = el => (el.tagName === 'INPUT' && FIELDS.includes(kind(el))) || el.tagName === 'TEXTAREA' || el.isContentEditable;
  const visible = el => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== 'hidden'; };

  function role(el) {
    const said = (el.getAttribute('role') || '').split(' ')[0];
    if (said) return said;
    const type = kind(el), tag = el.tagName;
    if (tag === 'A') return 'link';
    if (tag === 'BUTTON' || tag === 'SUMMARY' || (tag === 'INPUT' && ['button', 'submit', 'reset', 'image'].includes(type))) return 'button';
    if (tag === 'SELECT') return el.multiple || el.size > 1 ? 'listbox' : 'combobox';
    if (tag === 'INPUT') {
      if (type === 'checkbox' || type === 'radio') return type;
      if (el.getAttribute('list')) return 'combobox';
      return { search: 'searchbox', number: 'spinbutton' }[type] || 'textbox';
    }
    return isField(el) ? 'textbox' : '';
  }

  // The text of an element without what a screen reader leaves out.
  function text(el) {
    let out = '';
    for (const node of el.childNodes) {
      if (node.nodeType === 3) out += node.data;
      else if (node.nodeType === 1 && node.getAttribute('aria-hidden') !== 'true' && !['STYLE', 'SCRIPT'].includes(node.tagName)) {
        const style = getComputedStyle(node);
        if (style.display === 'none' || style.visibility === 'hidden') continue;
        const inner = node.tagName === 'IMG' ? node.alt : node.getAttribute('aria-label') || text(node);
        out += style.display.startsWith('inline') ? inner : ` ${inner} `;
      }
    }
    return tidy(out);
  }

  function name(el) {
    const by = el.getAttribute('aria-labelledby');
    if (by) return tidy(by.split(/\s+/).map(id => text(document.getElementById(id) || document.createElement('i'))).join(' '));
    if (tidy(el.getAttribute('aria-label'))) return tidy(el.getAttribute('aria-label'));
    if (el.labels && el.labels.length) {
      const own = [...el.labels].map(label => { const copy = label.cloneNode(true); copy.querySelectorAll('input, select, textarea').forEach(x => x.remove());
        return tidy(copy.textContent); }).join(' ');
      if (tidy(own)) return tidy(own);
    }
    if (isField(el) || el.tagName === 'SELECT') return tidy(el.getAttribute('title') || el.getAttribute('placeholder'));
    if (el.tagName === 'INPUT') return tidy(el.value || el.alt || el.title);
    return text(el) || tidy(el.getAttribute('title'));
  }

  // The words before a field that no label belongs to, as long as no other field is in between.
  function beside(el) {
    const fields = 'input:not([type=hidden]), select, textarea, [contenteditable=true]';
    for (let box = el.parentElement, n = 0; box && box !== document.body && n < 5; box = box.parentElement, n++) {
      if (box.querySelectorAll(fields).length > 1) return '';
      const before = [...box.querySelectorAll('*')].filter(x => (x.compareDocumentPosition(el) & 4) && !x.contains(el) && visible(x) && !x.children.length && !x.closest('button, a') && /\p{L}{2}/u.test(text(x)) && text(x).length <= 60);
      const own = before.filter(x => x.closest('label, th, td, dt, legend')).pop() || (name(el) ? null : before.pop());
      if (own) return text(own);
    }
    return '';
  }

  // Two labels for one field, one of them behind a window: the nearest is the one a person reads.
  function label(el) {
    if (!el.labels || el.labels.length < 2) return el.labels && el.labels.length || el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') ? '' : beside(el);
    const at = el.getBoundingClientRect(), far = x => { const r = x.getBoundingClientRect(); return Math.hypot(r.left - at.left, r.top - at.top); };
    return tidy([...el.labels].filter(visible).sort((a, b) => far(a) - far(b)).map(x => x.textContent)[0]).slice(0, 60);
  }

  function attribute(el) {
    for (const key of ['data-testid', 'data-test', 'data-test-id', 'data-cy']) if (el.getAttribute(key)) return `[${key}=${JSON.stringify(el.getAttribute(key))}]`;
    const id = el.id;
    if (id && !/\d{3,}|:|^(radix|mui|mat|headlessui|react)/.test(id) && document.querySelectorAll('#' + CSS.escape(id)).length === 1) return '#' + CSS.escape(id);
    const named = el.getAttribute('name');
    if (named && !['radio', 'checkbox'].includes(kind(el))) return `${el.tagName.toLowerCase()}[name=${JSON.stringify(named)}]`;
    return '';
  }

  function about(el) {
    const out = { role: role(el), name: name(el).slice(0, 160), css: attribute(el), nth: 0, alike: 1, secret: kind(el) === 'password', type: kind(el) };
    if (out.role && out.name) {
      const like = [...document.querySelectorAll('a, button, input, select, textarea, summary, [role], [contenteditable]')]
        .filter(x => x === el || (role(x) === out.role && visible(x) && name(x) === out.name));
      out.nth = Math.max(like.indexOf(el), 0);
      out.alike = like.length;
    }
    return out;
  }

  // A form that says which fields are still to be filled in has not been sent.
  const refused = el => !!el.form && el.form.matches(':invalid');

  // What a choice is about ("Pizza Size"), and what else could be chosen.
  function choices(el) {
    if (el.tagName === 'SELECT') return { options: [...el.options].filter(o => !o.disabled && tidy(o.text)).map(o => tidy(o.text).slice(0, 120)).slice(0, 200) };
    if (kind(el) !== 'radio') return {};
    const box = el.closest('fieldset, [role=radiogroup], [role=group]');
    const legend = box && box.tagName === 'FIELDSET' && [...box.children].find(x => x.tagName === 'LEGEND');
    const group = !box ? '' : box.hasAttribute('aria-labelledby') || box.hasAttribute('aria-label') ? name(box) : legend ? text(legend) : '';
    const all = el.name ? [...document.querySelectorAll('input[type=radio]')].filter(x => x.name === el.name && x.form === el.form) : [el];
    return { group: group.slice(0, 120), box: group && (box.getAttribute('role') || 'group'), about: el.name, options: all.filter(x => !x.disabled).map(name).filter(Boolean).slice(0, 60) };
  }

  const CONTROLS = 'a, button, input, select, textarea, summary, [role=button], [role=link], [role=tab], [role=menuitem], [role=menuitemcheckbox], ' +
    '[role=menuitemradio], [role=checkbox], [role=radio], [role=option], [role=switch], [role=treeitem], [contenteditable=true]';
  const pointed = el => getComputedStyle(el).cursor === 'pointer';

  function list() {
    const out = [], add = (el, more) => {
      const r = el.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
      if (!visible(el) || r.width < 4 || r.height < 4 || (!more.name && !more.css)) return;
      if (x > 0 && y > 0 && x < innerWidth && y < innerHeight) {  // behind something else nobody could click on it
        const top = document.elementFromPoint(x, y);
        if (top && !el.contains(top) && !top.contains(el)) return;
      }
      out.push({ ...more, field: isField(el), submit: !!el.form && ['submit', 'image'].includes(el.type), select: el.tagName === 'SELECT', x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: r.height });
    };
    for (const el of document.querySelectorAll(CONTROLS)) if (kind(el) !== 'hidden' && !el.disabled) add(el, about(el));
    for (const el of document.body.querySelectorAll('div, span, li, td, p, img, svg, label')) {
      if (!pointed(el) || el.closest(CONTROLS) || (el.parentElement && pointed(el.parentElement)) || (el.tagName === 'LABEL' && el.control && visible(el.control))) continue;
      const words = text(el);
      if (words && words.length <= 80) add(el, { role: '', name: words, css: attribute(el), nth: 0, secret: false, type: '' });
    }
    return out;
  }
  if (WORDS.list) return list();

  // The elements in a box that hold a short text themselves.
  const pieces = box => [...box.querySelectorAll('*')].filter(x => visible(x) && [...x.childNodes].some(n => n.nodeType === 3 && n.data.trim()) && text(x) && text(x).length <= 160);

  const said = new WeakMap(), keyed = new WeakSet();  // keyed: typed into since it was told. An amount that was there already and is typed again is one of the row, too
  let enter = 0, last = null, reading = false;
  function typed(el) {
    if (!el || !isField(el)) return;
    const value = el.isContentEditable ? el.innerText : el.value;
    if ((said.get(el) || '') === value && !(value && keyed.has(el))) return;
    said.set(el, value);
    keyed.delete(el);
    send({ op: 'type', value, label: label(el), ...about(el) });
  }

  document.addEventListener('click', e => {
    const hit = e.composedPath()[0];
    if (reading || !e.isTrusted || !(hit instanceof Element) || hit.closest('#__ns_bar')) return;
    const el = hit.closest(`${CONTROLS}, label, option`);
    const active = document.activeElement;
    if (active && active !== el) typed(active);
    if (!el) {  // no control by its name, but it looks like one
      let at = hit;
      while (at && at !== document.body && getComputedStyle(at).cursor === 'pointer' && at.parentElement && getComputedStyle(at.parentElement).cursor === 'pointer') at = at.parentElement;
      if (!at || at === document.body || getComputedStyle(at).cursor !== 'pointer') return;
      const words = text(at), all = pieces(at);
      if (all.length < 2) return void (words && words.length <= 80 && send({ op: 'click', role: '', name: words, css: attribute(at), nth: 0 }));
      const on = all.find(x => x === hit) || at.querySelector('h1, h2, h3, h4, h5, h6, [role=heading], strong, b') || all[0];  // a card or a line of a table: by one of its texts
      send({ op: 'click', role: '', name: text(on), css: '', nth: 0, box: ['ARTICLE', 'LI', 'TR'].includes(at.tagName) ? at.tagName.toLowerCase() : '',
             texts: all.map(text).slice(0, 40) });
      return;
    }
    if (isField(el) || ['SELECT', 'OPTION'].includes(el.tagName)) return;
    if (el.tagName === 'LABEL') {  // the click comes again from the field it belongs to, when that is one
      if (!el.control || visible(el.control)) return;
      return send({ op: 'click', role: '', name: name(el) || text(el), css: '', nth: 0 });
    }
    if (kind(el) === 'file') return send({ op: 'file', ...about(el) });
    if (e.detail === 0 && Date.now() - enter < 300) return send({ op: 'by_enter', ...about(el) });  // Enter in a form clicks its button: the Enter is there already
    if (['checkbox', 'radio'].includes(kind(el)) && el.tagName === 'INPUT') {
      if (!visible(el)) return el.labels && el.labels.length ? undefined : send({ op: 'click', ...about(el) });
      return send({ op: kind(el) === 'radio' || el.checked ? 'check' : 'uncheck', ...choices(el), ...about(el) });
    }
    send({ op: 'click', href: el.tagName === 'A' && el.target === '_blank' ? el.href : '', submit: !!el.form && kind(el) !== 'button', refused: refused(el) && ['submit', 'image'].includes(el.type), ...about(el) });
  }, true);
  document.addEventListener('focusin', e => { const now = e.composedPath()[0]; if (last && last !== now) typed(last); last = now;
    if (isField(now) && kind(now) !== 'password' && !said.has(now)) said.set(now, now.isContentEditable ? now.innerText : now.value);  // what the site put there was not typed
  }, true);
  document.addEventListener('input', e => { if (e.isTrusted) keyed.add(e.composedPath()[0]); }, true);
  document.addEventListener('change', e => {
    const el = e.composedPath()[0];
    if (el.tagName !== 'SELECT') return typed(el);
    const active = document.activeElement;
    if (active && active !== el) typed(active);
    send({ op: 'choose', value: tidy((el.selectedOptions[0] || {}).text), ...choices(el), ...about(el) });
  }, true);
  document.addEventListener('keydown', e => {
    if (e.key !== 'Enter' || !e.isTrusted || e.shiftKey) return;
    const el = e.composedPath()[0];
    if (el.tagName === 'TEXTAREA' || (el.isContentEditable && !el.closest('form'))) return;
    if (!isField(el)) return;
    typed(el);
    enter = Date.now();
    send({ op: 'enter', refused: refused(el), ...about(el) });
  }, true);
  window.__nsTyped = () => typed(document.activeElement);

  // The bar at the bottom, out of reach of the page's own style.
  if (!top) return;
  function bar() {
    if (!document.body || document.getElementById('__ns_bar')) return;
    const host = document.createElement('div');
    host.id = '__ns_bar';
    host.setAttribute('aria-hidden', 'true');
    host.style.cssText = 'all:initial;position:fixed;left:50%;bottom:18px;transform:translateX(-50%);z-index:2147483647';
    const root = host.attachShadow({ mode: 'closed' });
    root.innerHTML = `<style>
      div { display:flex; align-items:center; gap:10px; background:#1b1a2b; color:#fff; font:600 14px system-ui, sans-serif; padding:8px 8px 8px 16px; border-radius:16px;
            box-shadow:0 10px 36px #0006; white-space:nowrap }
      i { width:10px; height:10px; border-radius:50%; background:#ff5a3c; animation:b 1.2s infinite } @keyframes b { 50% { opacity:.25 } }
      button { all:unset; cursor:pointer; padding:9px 14px; border-radius:10px; font:600 14px system-ui, sans-serif; background:#34324d; color:#fff }
      button:hover { background:#454267 } button.done { background:#ff7a2f; color:#1b1a2b } button[hidden] { display:none } button.done:hover { background:#ff9150 } button:focus-visible { outline:2px solid #fff }
    </style><div><i></i><span></span><button class="read"></button><button class="done"></button></div>`;
    root.querySelector('span').textContent = location.href === 'about:blank' && WORDS.opening || WORDS.recording;
    root.querySelector('.read').textContent = WORDS.read;
    root.querySelector('.read').hidden = !WORDS.read;
    root.querySelector('.done').textContent = WORDS.done;
    root.querySelector('.done').onclick = () => { typed(last); send({ op: 'done' }); };
    root.querySelector('.read').onclick = () => { reading = true; root.querySelector('span').textContent = WORDS.pick; };
    document.documentElement.appendChild(host);
    const frame = document.createElement('div');
    frame.style.cssText = 'all:initial;position:fixed;z-index:2147483646;pointer-events:none;border:3px solid #ff7a2f;border-radius:6px;display:none';
    root.appendChild(frame);
    const under = e => { const el = document.elementFromPoint(e.clientX, e.clientY); return el && !host.contains(el) && el !== host ? el : null; };
    document.addEventListener('mousemove', e => {
      const el = reading && under(e);
      frame.style.display = el ? 'block' : 'none';
      if (!el) return;
      const r = el.getBoundingClientRect();
      Object.assign(frame.style, { left: `${r.left - 4}px`, top: `${r.top - 4}px`, width: `${r.width + 2}px`, height: `${r.height + 2}px` });
    }, true);
    for (const type of ['pointerdown', 'mousedown', 'mouseup', 'click']) {
      document.addEventListener(type, e => {
        const el = reading && under(e);
        if (!el) return;
        e.preventDefault();
        e.stopImmediatePropagation();
        if (type !== 'click') return;
        const value = tidy(el.innerText || el.value || '').slice(0, 300);
        if (value) send({ op: 'read', value });
        reading = false;
        frame.style.display = 'none';
        root.querySelector('span').textContent = value ? `${WORDS.taken} ${value.slice(0, 28)}` : WORDS.recording;
      }, true);
    }
  }
  // The browser offers to translate a page in another language. The buttons would then have names that the site itself does not know.
  const asItIs = () => { const meta = document.createElement('meta'); meta.name = 'google'; meta.content = 'notranslate'; document.head?.append(meta); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => { asItIs(); bar(); }); else { asItIs(); bar(); }
})();
