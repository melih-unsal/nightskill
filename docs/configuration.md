---
description: "nightskill environment variables, app definitions and versioned prompts."
---

# Configuration

Everything is documented in [`.env.example`](https://github.com/melih-unsal/nightskill/blob/main/.env.example). The most useful knobs:

| Variable | Default | Meaning |
| --- | --- | --- |
| `NIGHTSKILL_QUEUE_BACKEND` | `hatchet` | `hatchet` or `celery` (both behind the same `TaskQueue`) |
| `NIGHTSKILL_MAX_PARALLEL_AGENTS` | `2` | explorers running at the same time |
| `NIGHTSKILL_DESKTOP_SLOTS` | `2` | desktops in the sandbox container |
| `NIGHTSKILL_EXTRA_SLOTS` | empty | Windows and macOS daemons, `name=url` pairs separated by commas |
| `NIGHTSKILL_DAEMON_TOKEN` | empty | shared token for those daemons (`X-Nightskill-Token`) |
| `NIGHTSKILL_ALLOWED_HOSTS` | empty | names by which the daemon and the API may be asked, besides an address, `localhost` and names of your own network. For a server behind a domain name |
| `NIGHTSKILL_BIND` | `127.0.0.1` | the address on which `docker compose` serves the UI, the API, Langfuse and Grafana. They have no login of their own, so `0.0.0.0` is for a network you trust |
| `NIGHTSKILL_AUTOSTART` | `1` | `0`: the learned tools never start a daemon themselves (set it in the MCP server's environment) |
| `NIGHTSKILL_AUTO_UPDATE` | `1` | `0`: learned apps keep the runtime they were made with after an update of nightskill |
| `NIGHTSKILL_MAX_RUN_USD` | `0.50` | budget per run |
| `L0_MIN_OCCURRENCES` | `3` | times an L2 item must be seen to become an L0 candidate |
| `L0_MIN_CONFIDENCE` | `0.8` | confidence an L2 item needs to become an L0 candidate |
| `L1_MAX_TOKENS` | `600` | token budget of each agent's L1 |
| `NIGHTSKILL_EMBEDDING_PROVIDER` | `local` | `local` (Qwen3-Embedding-0.6B) or `voyage` |
| `NIGHTSKILL_REDIS_URL` | the compose Redis | `fakeredis://` is an in-process Redis (lite mode sets it) |
| `NIGHTSKILL_BROWSER_HEADLESS` | on without a screen, else off | headless browser slot: screenshots and clicks use the page's viewport (lite mode sets it). Unset, a machine with no `DISPLAY` (a server, CI) runs headless |
| `NIGHTSKILL_BROWSER_CDP_URL` | | drive your own running Chrome (`http://127.0.0.1:9222`) in a tab of its own: your logins, your IP |
| `NIGHTSKILL_BROWSER_PROFILE_DIR` | | keep one browser profile on disk, so sites meet the same returning browser |
| `NIGHTSKILL_HUMAN_MOUSE` | `auto` | move the mouse like a person (curved paths, Fitts's law timing, a held click): `auto` only where a bot detection script or cookie is seen, on CAPTCHAs and with a saved login; `always`; `off`. Also on the Settings page |
| `NIGHTSKILL_SITE_LOGIN` | `true` | when a web app asks to log in: type the login saved for the site (Settings or `nightskill credentials set`), else ask you, and ask you for a 2FA code; the session is then saved. A switch on the Settings page too |
| `NIGHTSKILL_BROWSER_SESSIONS` | `true` | start the sandbox browser with the site's login saved by `nightskill session export` (a switch on the Settings page too). Session files are in `<data_dir>/sessions`, readable by you only; they are keys to the accounts, keep them out of repositories |
| `NIGHTSKILL_BROWSER_CHANNEL` | | `chrome` or `msedge`: the installed browser instead of Playwright's Chromium |
| `NIGHTSKILL_CAPTCHA_SOLVER` | `full` | `full` answers CAPTCHAs, `checkbox` only ticks "I am not a robot" boxes, `off` |
| `NIGHTSKILL_CAPTCHA_DENY` | | hosts where CAPTCHAs are never solved (`mybank.example,.gov`) |
| `NIGHTSKILL_DIRECT` | `1` | read a site's lists from its own data address when one was found ([how](outputs.md#reading-a-site-without-opening-it)); `0` always reads the page |
| `NIGHTSKILL_KEEP_CALLS` | `1` | each app keeps its calls of the last day, so that [`nightskill job save`](jobs.md) can make one command of them; `0` keeps none |
| `NIGHTSKILL_CHAT_MAX_USD` | `0.05` | what the model may cost for one request in [Slack, WhatsApp or Telegram](chat.md#in-your-own-words) |
| `NIGHTSKILL_CLAUDE_E2E` | `true` | after the tests, try one verified tool end to end with the `claude` CLI when it is installed |
| `NIGHTSKILL_LOG_FILE` | empty | write the JSON logs to this file instead of stdout |

Apps live in [`config/apps.yaml`](https://github.com/melih-unsal/nightskill/blob/main/config/apps.yaml): how to launch and reset them, the learning goal and
hints for naming tools. `prepare` is a command that writes the settings an app starts with; it runs only in nightskill's own
desktop, never in your home folder. Apps the app finder adds go to `data/apps.user.yaml` in the same format (a name in
`config/apps.yaml` wins). `ALLOW_APP_INSTALL` (default `true`, a build argument of the desktop image) lets
the finder install apps you confirm. Prompts are versioned files in [`nightskill/prompts/`](https://github.com/melih-unsal/nightskill/blob/main/nightskill/prompts); select
another version with `NIGHTSKILL_PROMPT_<NAME>=v2`.
