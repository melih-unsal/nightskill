"""The mouse moved the way a person moves it, for a browser that acts in someone's place.

A script's mouse jumps: it appears on the exact center of a button, clicks in the same millisecond, and never passes
over anything on the way. A person's hand travels: on a curve, fast in the middle and slow at both ends, a little
shaky, sometimes past the target and back, and lands somewhere on the button, not on its center pixel. Long moves
take longer than short ones, and small targets longer than big ones (Fitts's law). Then the button is held down for a
moment before it is released.

Pure functions here (the path, the timings, where on a box to land); drivers/browser.py plays them with Playwright's
mouse. NIGHTSKILL_HUMAN_MOUSE (on by default, and a switch on the Settings page) turns it off: then the mouse is
moved and clicked directly, which is faster.
"""

from __future__ import annotations

import math
import random

Point = tuple[float, float]


def _ease(t: float) -> float:
    """Slow start, fast middle, slow end (a minimum-jerk profile)."""
    return t * t * t * (10 - 15 * t + 6 * t * t)


def duration_s(distance: float, target_size: float = 40.0, rng: random.Random | None = None) -> float:
    """How long the hand takes (Fitts's law): longer for far and for small targets, with a person's variation."""
    rng = rng or random.Random()
    index = math.log2(1 + distance / max(target_size, 4.0))
    return max(0.08, min(1.4, (0.09 + 0.11 * index) * rng.uniform(0.85, 1.2)))


def path(start: Point, end: Point, target_size: float = 40.0, rng: random.Random | None = None,
         straight: bool = False) -> list[tuple[float, float, float]]:
    """The points the mouse passes from start to end, each with the pause (s) before it. Ends exactly on `end`.

    straight: a direct line, still with a person's speed. For a menu that opened on mouse over: a curve, a shake
    or an overshoot can leave the menu, and it closes before the click (a person moves carefully there too)."""
    rng = rng or random.Random()
    (x0, y0), (x1, y1) = start, end
    dx, dy = x1 - x0, y1 - y0
    dist = math.hypot(dx, dy)
    if dist < 2:
        return [(x1, y1, 0.0)]
    total = duration_s(dist, target_size, rng)
    steps = max(6, min(60, int(total * 60)))  # about one point per screen frame
    # A curve, not a ruler line: two control points pushed to one side of the straight line.
    nx, ny = -dy / dist, dx / dist
    bend = 0.0 if straight else rng.uniform(0.05, 0.22) * dist * rng.choice((-1, 1))
    c1 = (x0 + dx * rng.uniform(0.2, 0.4) + nx * bend, y0 + dy * rng.uniform(0.2, 0.4) + ny * bend)
    c2 = (x0 + dx * rng.uniform(0.6, 0.8) + nx * bend * rng.uniform(0.3, 0.9),
          y0 + dy * rng.uniform(0.6, 0.8) + ny * bend * rng.uniform(0.3, 0.9))
    # A far move sometimes goes a little past the target and comes back.
    overshoot = not straight and dist > 300 and rng.random() < 0.3
    goal = (x1 + dx / dist * rng.uniform(4, 12), y1 + dy / dist * rng.uniform(4, 12)) if overshoot else (x1, y1)
    out: list[tuple[float, float, float]] = []
    shake = 0.0 if straight else min(1.5, dist / 200)
    for i in range(1, steps + 1):
        t = _ease(i / steps)
        u = 1 - t
        x = u ** 3 * x0 + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t ** 3 * goal[0]
        y = u ** 3 * y0 + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t ** 3 * goal[1]
        if i < steps:
            x, y = x + rng.gauss(0, shake), y + rng.gauss(0, shake)
        out.append((x, y, total / steps))
    if overshoot:
        back = max(3, int(rng.uniform(4, 8)))
        gx, gy = goal
        for i in range(1, back + 1):
            t = _ease(i / back)
            out.append((gx + (x1 - gx) * t, gy + (y1 - gy) * t, rng.uniform(0.012, 0.025)))
    out[-1] = (x1, y1, out[-1][2])
    return out


def point_in(box: tuple[float, float, float, float], rng: random.Random | None = None) -> Point:
    """Where a person lands on a box (x, y, w, h): near the middle, rarely on its exact center, never off it."""
    rng = rng or random.Random()
    x, y, w, h = box
    px = x + w / 2 + rng.gauss(0, w / 8)
    py = y + h / 2 + rng.gauss(0, h / 8)
    margin_x, margin_y = min(w * 0.2, 6), min(h * 0.2, 4)
    return (min(max(px, x + margin_x), x + w - margin_x), min(max(py, y + margin_y), y + h - margin_y))


def press_s(rng: random.Random | None = None) -> float:
    """How long the button stays down in a click."""
    return (rng or random.Random()).uniform(0.05, 0.13)


def think_s(rng: random.Random | None = None) -> float:
    """The short stop on the target before the press."""
    return (rng or random.Random()).uniform(0.04, 0.16)


def wheel_steps(delta_px: float, rng: random.Random | None = None) -> list[tuple[float, float]]:
    """A scroll as wheel notches (pixels, pause before it): a wheel turns a notch at a time, not 360px at once."""
    rng = rng or random.Random()
    sign = 1 if delta_px >= 0 else -1
    left = abs(delta_px)
    out: list[tuple[float, float]] = []
    while left > 0:
        notch = min(left, 100.0)
        out.append((sign * notch, rng.uniform(0.03, 0.09)))
        left -= notch
    return out


# What a page carries when something on it scores how its visitor moves (auto mode). These collect from the first
# mouse move, long before a challenge is shown: so the hand is turned on when they are seen on the page, not when a
# CAPTCHA appears. Read in the page; cookies the page cannot read are checked by the driver (WATCH_COOKIES).
WATCH_JS = r"""() => {
  const srcs = [...document.scripts].map(s => s.src).concat([...document.querySelectorAll('iframe')].map(f => f.src))
    .filter(Boolean).join(' ');
  const hits = [];
  const src = {
    recaptcha: /\/recaptcha\/(api|enterprise)[^ ]*\.js|google\.com\/recaptcha|recaptcha\.net/,
    hcaptcha: /hcaptcha\.com/, turnstile: /challenges\.cloudflare\.com/, arkose: /arkoselabs\.com|funcaptcha/,
    datadome: /datadome\.co/, perimeterx: /perimeterx|px-cdn\.net|px-cloud\.net|\/px\/client/,
    kasada: /\/ips\.js|kasada/, akamai: /akam\/|\/akam-|_bm\//, imperva: /_Incapsula_Resource|\/reese84/,
  };
  for (const [name, re] of Object.entries(src)) if (re.test(srcs)) hits.push(name);
  const glob = { akamai: 'bmak', perimeterx: '_pxAppId', kasada: 'KPSDK', datadome: 'ddjskey',
                 cloudflare: '_cf_chl_opt', recaptcha: 'grecaptcha', hcaptcha: 'hcaptcha' };
  for (const [name, key] of Object.entries(glob)) if (key in window && !hits.includes(name)) hits.push(name);
  return hits;
}"""

# Cookie names the bot detection services set (some are httpOnly: the driver reads them from the browser).
WATCH_COOKIES = {
    "_abck": "akamai", "bm_sz": "akamai", "ak_bmsc": "akamai", "_px3": "perimeterx", "_pxhd": "perimeterx",
    "datadome": "datadome", "reese84": "imperva", "incap_ses": "imperva", "cf_clearance": "cloudflare",
    "__cf_bm": "cloudflare", "KP_UIDz": "kasada",
}


def watchers_in(cookie_names: list[str]) -> list[str]:
    out: list[str] = []
    for name in cookie_names:
        for prefix, who in WATCH_COOKIES.items():
            if name.startswith(prefix) and who not in out:
                out.append(who)
    return out
