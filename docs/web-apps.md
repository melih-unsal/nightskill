---
description: "Web apps that are hard to reach: TLS-inspecting proxies, bot checks, CAPTCHAs, cookie walls, strict risk controls, your own login in the sandbox browser, and a mouse that moves like a person's."
---

# Hard to reach web apps

Before the agents explore a web app, the app has to be on the screen. Often something else is there first: a
certificate error, a bot check, a CAPTCHA or a cookie wall. This page covers what nightskill does about each of
them, and what to set for sites with strict risk controls, such as banks.

Try it on one page, without the API or a database (both need a display):

```bash
nightskill access https://pypi.org/                         # certificate errors, bot checks, overlays
nightskill captcha https://nopecha.com/demo/textcaptcha     # CAPTCHAs; --record DIR keeps a video
```

## Behind a TLS-inspecting proxy

A corporate or sandbox proxy that inspects HTTPS signs every site with its own CA. curl, git and Python find that CA
in a bundle (`SSL_CERT_FILE`, `REQUESTS_CA_BUNDLE`). Chromium on Linux does not: it reads only its own root store and
the NSS database, so pages fail with `ERR_CERT_AUTHORITY_INVALID`.

Before the first browser starts, the sandbox copies the CAs of that bundle into the NSS database
([`nightskill/sandbox/trust.py`](https://github.com/melih-unsal/nightskill/blob/main/nightskill/sandbox/trust.py)).
Verification stays on: a site no trusted CA signed still fails, and leaf certificates in the bundle sign nothing.
Set `NIGHTSKILL_CA_BUNDLE` when none of those variables is set. It needs `certutil` (`libnss3-tools`, already in the
desktop image). Both NSS locations (`~/.pki/nssdb` and `~/.local/share/pki/nssdb`) are kept in step.

Recordings with a fresh sandbox browser: [before](access/before-main.mp4) (every launch fails) and
[after](access/after-access-agent.mp4) (pypi.org, crates.io, nodejs.org, rubygems.org and hex.pm open).

## The access agent

A small LangGraph agent
([`nightskill/agents/access.py`](https://github.com/melih-unsal/nightskill/blob/main/nightskill/agents/access.py))
gets the app itself on the screen. It reads the page for free first: title, HTTP status, load error, frames,
overlays. A vision model looks at a screenshot only when those cannot tell, when a fix did not work, and once at the
end to confirm the app is usable. That is about $0.0003 a look on the small tier.

| The page shows | The agent |
| --- | --- |
| `ERR_CERT_AUTHORITY_INVALID` | follows the chain the server sends to a CA the OS or the bundle trusts, adds that one CA to the browser and restarts it |
| "Just a moment...", no widget | waits 3 to 6 s (up to four times), then reloads once |
| an "I am human" box (Cloudflare Turnstile) | hands it to the explorer at once, which ticks it; waiting never passes it |
| a cookie wall or a modal | clicks reject, close or accept, in that order, else the point the vision model found, else Escape |
| 429, a proxy or DNS error | backs off and reloads |

The sandbox browser starts without the automation switch, so `navigator.webdriver` is false and plugins, languages
and `window.chrome` are present. On the [nopecha.com Cloudflare demo](access/nopecha-bot-check.mp4) the old browser
stayed on the check after every tick. The new one passes on the first tick.

## CAPTCHAs

The solver
([`nightskill/agents/captcha.py`](https://github.com/melih-unsal/nightskill/blob/main/nightskill/agents/captcha.py))
finds CAPTCHAs in the page and its frames without a model call. A vision model answers only what needs eyes. It runs
when the access agent sees a check, when an explorer opens a page with one, and when the explorer calls the
`solve_captcha` tool.

| CAPTCHA | The solver |
| --- | --- |
| a distorted code and a field | reads it and types it. A form with nothing else is submitted, and a new picture means a wrong reading, so it reads again (3 tries). In a bigger form only the code's field is filled |
| "I am not a robot" (reCAPTCHA, hCaptcha, Turnstile) | ticks the box; no model call |
| "Select all images with..." (reCAPTCHA) | sends the picture with the tiles numbered on it, clicks the tiles the model names, looks again at tiles that fade in new pictures, then Verify |
| other image puzzles (hCaptcha, Arkose) | the model gives the points to click and the submit button |

[![The CAPTCHA solver: a code typed into a members area gate, and text CAPTCHAs of many styles on the nopecha.com demo](captcha/captcha-solver.png)](captcha/captcha-solver.mp4)

### Measured

With Claude Sonnet (the `captcha` role):

- On the CAPTCHA lab
  ([`nightskill/demo/captcha_lab.py`](https://github.com/melih-unsal/nightskill/blob/main/nightskill/demo/captcha_lab.py)),
  a members area whose server checks the answer, 10 of 10 readings were right on the first try, at about $0.0014 each.
- On the [nopecha.com text demo](https://nopecha.com/demo/textcaptcha), which mixes many styles and checks nothing,
  most readings match the picture and the hardest ones do not.

Image puzzles depend on how much the site trusts the browser, not on the model. On the
[nopecha.com reCAPTCHA demo](https://nopecha.com/demo/recaptcha) (v2, hard), from one cloud IP with the same model:

| Browser | Passed | |
| --- | ---: | --- |
| headless, Playwright's `chrome-headless-shell` | 0 of 4 | 8 to 14 puzzles each, every answer refused ([video](captcha/recaptcha-hard-live.mp4)) |
| headless, full Chromium (the default without a window) | 1 of 3 | |
| headless, full Chromium, with the human mouse | 0 of 2 | later the same day, same IP; a third run did not load the widget |
| a window (the Docker desktop, or `--lite --show-browser`) | 4 of 4 | 1 to 9 puzzles, about $0.02 a run ([video](captcha/recaptcha-headed-live.mp4)) |

The answers were right even when refused: for one refused "fire hydrant" puzzle, the model named exactly the three
hydrant tiles. A browser reCAPTCHA distrusts gets noisy pictures and a new puzzle after every right answer. hCaptcha
was not tested.

Settings: `NIGHTSKILL_CAPTCHA_SOLVER` (`full`, `checkbox` to only tick boxes, or `off`),
`NIGHTSKILL_CAPTCHA_MAX_ATTEMPTS`, `NIGHTSKILL_CAPTCHA_MAX_USD` (per page), and `NIGHTSKILL_CAPTCHA_DENY`, hosts
where CAPTCHAs are never solved. Solve CAPTCHAs only where the site's terms allow automation.

## Sites with strict risk controls

Banks and similar sites score much more than a CAPTCHA: the device and its history, the IP, the browser's TLS
fingerprint, how the mouse moves, and how many sessions use an account at once. A fresh sandbox browser on a cloud
IP, with several agents in parallel, scores low. A browser the site already knows scores higher.

nightskill does not fake the device or the network: no proxy pools, no made up fingerprints. It can use the browser
and network the site already knows:

| Setting | What the site sees |
| --- | --- |
| `NIGHTSKILL_BROWSER_CDP_URL=http://127.0.0.1:9222` | your own Chrome, with your profile, logins and IP. The agent works in a tab of its own and never closes your browser. Chrome 136+ opens the port only with its own `--user-data-dir` |
| `nightskill session export URL` | your login inside the sandbox browser ([below](#your-login-in-the-sandbox-browser)) |
| `NIGHTSKILL_BROWSER_PROFILE_DIR=~/.nightskill/profile` | the same returning browser on every run: cookies, logins and history stay, even across resets |
| `NIGHTSKILL_BROWSER_CHANNEL=chrome` | installed Google Chrome (or `msedge`) instead of Playwright's Chromium |
| `NIGHTSKILL_HUMAN_MOUSE=auto` | a mouse that moves like a person's ([below](#a-mouse-that-moves-like-a-persons)) |
| `--lite --show-browser` | a window instead of a headless browser |
| nightskill on your own computer | your home or office IP: lite mode and `nightskill daemon --web-only` run the browser where they run |

For such a site you can also list it in `NIGHTSKILL_CAPTCHA_DENY`, run one agent
(`NIGHTSKILL_MAX_PARALLEL_AGENTS=1`, lite mode's default), keep the exploration read only, and use the site's own
API (open banking) where there is one. None of this was tested on a bank.

## Your login in the sandbox browser

Copying a Chrome profile folder does not carry your logins, because Chrome encrypts cookies with an OS key. So
nightskill reads them from your running Chrome, one site at a time:

```bash
# Chrome with a debugging port. Chrome 136+ needs a separate profile folder for it; log in to the site there.
google-chrome --remote-debugging-port=9222 --user-data-dir=~/.nightskill/chrome

nightskill session export https://app.example --cdp http://127.0.0.1:9222
nightskill session list              # sites and counts, never cookie values
nightskill session delete app.example
```

Only that site's cookies and local storage are kept, in `<data_dir>/sessions/<host>.json`, readable only by you.
Runs on the site, or a subdomain of it, then start their sandbox browser logged in. The session goes to the browser
at launch and nowhere else: not into a run's state, events, logs or database.

The Settings page lists saved sessions, deletes them, and turns their use on (the default) or off. So does
`NIGHTSKILL_BROWSER_SESSIONS`. A session file is a key to the account, so keep it out of repositories.

![The saved browser sessions card on the Settings page: the switch, and the saved sites with their cookie counts](settings/settings-sessions.png)

## A mouse that moves like a person's

The agent acts in your place, so in a browser it moves the mouse the way you would. It takes a curved path, slows
down near the target, lands somewhere on the button rather than its center pixel, and holds the click for a moment.
The wheel scrolls one notch at a time.

`NIGHTSKILL_HUMAN_MOUSE`, also on the Settings page:

- `auto` (the default) uses it where it matters: on a site with a bot detection script or cookie (reCAPTCHA,
  hCaptcha, Turnstile, Akamai, PerimeterX, DataDome, Kasada, Imperva), on CAPTCHAs, and with a saved login.
  Elsewhere the mouse goes straight, which is faster.
- `always` uses it everywhere. Each click then takes about 0.3 to 1 s longer.
- `off` never uses it.

Those scripts record the mouse from the first move, before any challenge shows. So `auto` checks for them when a
page opens rather than waiting for a CAPTCHA. On the reCAPTCHA test above it made no difference: there, the headless
browser and the cloud IP mattered more.
