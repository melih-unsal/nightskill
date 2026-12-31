"""What lies over the control a step needs, and what to do about it.

A person does not stop when a site shows "What's new" over the page: they close it and go on. So does a tool, but only
where closing decides nothing. A popup that asks a question, reports an error, wants terms accepted or holds a form is
left alone, and the step fails with what it says and which buttons it has.

* `popup`: closed with its Close, Not now or X, or with the only button of an announcement (OK, Continue).
* `cover`: something without a control of its own (a loading screen): waited for.
* `field`: the hint a rich text field draws over itself ("Type a message"): the field gets the focus instead.
"""

from __future__ import annotations

import re
from typing import Any

COVER_WAIT_S = 15.0  # a loading screen
MAX_POPUPS = 3  # one after the other, for one step

# (el): what is at the middle of el. (null): the popup that lies over the middle of the page.
COVER_JS = r"""(el) => {
  const up = (n) => n.parentElement || (n.getRootNode() instanceof ShadowRoot ? n.getRootNode().host : null);
  const inside = (n, box) => { for (let p = n; p; p = up(p)) if (p === box) return true; return false; };
  const at = (x, y) => { let h = document.elementFromPoint(x, y);
    while (h && h.shadowRoot) { const d = h.shadowRoot.elementFromPoint(x, y); if (!d || d === h) break; h = d; } return h; };
  const seen = (n) => { const r = n.getBoundingClientRect(), s = getComputedStyle(n);
    return r.width > 2 && r.height > 2 && s.visibility !== 'hidden' && s.display !== 'none' && parseFloat(s.opacity) > 0.05; };
  const text = (n) => (n.innerText || '').replace(/\s+/g, ' ').trim();
  const CONTROL = 'button, [role=button], a[href], input, select, textarea, [contenteditable=""], [contenteditable=true], iframe';
  const FIELD = 'input:not([type=button]):not([type=submit]):not([type=checkbox]):not([type=hidden]), select, textarea, [contenteditable=""], [contenteditable=true], iframe';
  const DIALOG = 'dialog[open], [role=dialog], [role=alertdialog], [aria-modal=true]';
  let x = innerWidth / 2, y = innerHeight / 2;
  if (el) { const r = el.getBoundingClientRect(); x = r.left + r.width / 2; y = r.top + r.height / 2; }
  const hit = at(x, y);
  if (!hit || (el && (inside(hit, el) || inside(el, hit)))) return {kind: 'free'};
  // The outermost dialog, else the outermost box that floats over the page: neither may hold the control itself.
  let dialog = null, floats = null;
  for (let p = hit; p && p !== document.body && p !== document.documentElement && !(el && inside(el, p)); p = up(p)) {
    if (p.matches(DIALOG)) dialog = p;
    if (['fixed', 'absolute', 'sticky'].includes(getComputedStyle(p).position)) floats = p;
  }
  let box = dialog || floats;
  // The dark sheet behind a popup is often a neighbour of the popup, not its parent.
  if (!dialog && box && !box.querySelector(CONTROL)) {
    const open = Array.from(document.querySelectorAll(DIALOG)).filter(d => seen(d) && !(el && inside(el, d)));
    const b = box.getBoundingClientRect();
    if (open.length && b.width * b.height > innerWidth * innerHeight * 0.5) box = dialog = open[open.length - 1];
  }
  if (!box) return el ? {kind: 'other', text: text(hit).slice(0, 200)} : {kind: 'free'};
  const controls = Array.from(box.querySelectorAll(CONTROL)).filter(seen);
  if (!controls.length) {
    if (!el) return {kind: 'free'};
    const near = el.closest('input, textarea, [contenteditable=""], [contenteditable=true]');
    const a = box.getBoundingClientRect(), r = el.getBoundingClientRect();
    if (near && a.width <= r.width + 40 && a.height <= r.height + 40) return {kind: 'field'};
    return {kind: 'cover', text: text(box).slice(0, 200)};
  }
  const r = box.getBoundingClientRect();
  if (!dialog && r.width * r.height < innerWidth * innerHeight * 0.1) return {kind: el ? 'other' : 'free', text: text(box).slice(0, 200)};
  document.querySelectorAll('[data-ns-way]').forEach(n => n.removeAttribute('data-ns-way'));
  const buttons = [];
  for (const b of box.querySelectorAll('button, [role=button], input[type=button], input[type=submit]')) {
    if (!seen(b) || b.disabled) continue;
    const icon = b.querySelector('[data-icon]') || (b.matches('[data-icon]') ? b : null);
    const name = (b.getAttribute('aria-label') || text(b) || b.value || b.title || (icon && icon.getAttribute('data-icon')) || '').trim();
    b.setAttribute('data-ns-way', String(buttons.length));
    buttons.push(name.slice(0, 80));
  }
  return {kind: 'popup', text: text(box).slice(0, 400), form: Array.from(box.querySelectorAll(FIELD)).some(seen), buttons};
}"""


def _whole(words: str) -> re.Pattern[str]:
    return re.compile(rf"\s*(?:{words})\s*[.!]?\s*", re.I)


CLOSE = _whole(
    r"close( (dialog|window|popup|modal|banner))?|dismiss|no,? thanks|not now|(maybe |remind me )?later|skip|got it|×|✕|✖|x|x-alt|"
    r"(ic-)?close|(reject|decline) all|(only )?(necessary|essential)( cookies)? only|"
    r"kapat|şimdi değil|(daha )?sonra|atla|anladım|tümünü reddet|schließen|nicht jetzt|später|verstanden|alle ablehnen|"
    r"fermer|pas maintenant|plus tard|compris|tout refuser|cerrar|ahora no|más tarde|entendido|rechazar todo|"
    r"fechar|agora não|mais tarde|entendi|chiudi|non ora|più tardi|ho capito|sluiten|niet nu|zamknij|nie teraz|"
    r"закрыть|не сейчас|понятно|关闭|關閉|以后再说|閉じる|後で|닫기|나중에")
NOTED = _whole(r"ok|okay|continue|done|tamam|devam|devam et|bitti|weiter|fertig|continuer|d'accord|continuar|aceptar|listo|"
               r"avanti|continua|doorgaan|dalej|продолжить|ок|继续|确定|続ける|계속|확인")
MORE = _whole(r"(learn|read|see|find out) more|what'?s new|daha fazla( bilgi)?|ayrıntılar|mehr erfahren|en savoir plus|más información|"
              r"saiba mais|scopri di più|meer informatie|подробнее")
# Next to one of these the popup asks something, and its Close is an answer too.
ASKS = _whole(r"cancel|no|yes|keep( .*)?|don'?t .*|delete.*|discard.*|leave.*|iptal|vazge\w*|hayır|evet|.*\bsil|abbrechen|nein|ja|"
              r"annuler|non|oui|cancelar|não|sí|sim|annulla|annuleren|nee|anuluj|nie|отмена|нет|да|取消|キャンセル|취소")
WRONG = re.compile(r"\b(error|failed|failure|couldn'?t|could not|unable to|went wrong|not sent|hata|başarısız|gönderilemedi|"
                   r"yapılamadı|olmadı|fehler|erreur|échec|errore?|falha|falló|ошибка)\b|错误|エラー|오류", re.I)
BINDS = re.compile(r"\b(terms|conditions|agree\w*|consent|pay(ment)?|purchase|subscri\w+|delete\w*|log ?out|sign ?out|"
                   r"şartlar\w*|koşullar\w*|sözleşme\w*|ödeme\w*|satın|abone\w*|silin\w*|çıkış|agb|nutzungsbedingungen|"
                   r"conditions d'utilisation|términos|termos|termini)\b", re.I)


# The box of an advertisement or a tip of the day. A window with it is never what a tool opened to read.
NOT_AGAIN = re.compile(r"(don'?t|do not|never) (show|display|tell|remind)|show (this )?(again|at start)", re.I)


class InTheWay(Exception):
    """Something lies over the control, and it is not for a tool to remove."""


def way_out(popup: dict[str, Any]) -> tuple[int | None, str]:
    """Which button of the popup closes it without deciding anything, else None and why it is left alone."""
    names, said = [str(n) for n in popup.get("buttons") or []], str(popup.get("text") or "")
    if popup.get("form"):
        return None, "it has a field to fill in"
    if WRONG.search(said):
        return None, "it reports a problem"
    if any(ASKS.fullmatch(n) for n in names):
        return None, "it asks a question"
    if (close := next((i for i, n in enumerate(names) if CLOSE.fullmatch(n)), None)) is not None:
        return close, ""
    noted = [i for i, n in enumerate(names) if NOTED.fullmatch(n)]
    if len(noted) == 1 and all(i in noted or MORE.fullmatch(n) for i, n in enumerate(names)):
        return (None, "it wants an agreement") if BINDS.search(said) else (noted[0], "")
    return None, "none of its buttons only closes it"


def title(found: dict[str, Any], length: int = 120) -> str:
    said = " ".join(str(found.get("text") or "").split())
    return said if len(said) <= length else said[:length].rstrip() + "..."


def left_alone(popup: dict[str, Any], why: str = "") -> str:
    """The error for a popup that stays: `why` it was not touched, else it was closed and is still there."""
    names = ", ".join(f"'{n}'" for n in popup.get("buttons") or [] if n) or "none with a name"
    return (f"a popup is in the way: \"{title(popup, 200)}\" (its buttons: {names}). "
            + (f"It was left alone because {why}" if why else "Closing it did not make it go away")
            + ". Answer it in the window, then try again")
