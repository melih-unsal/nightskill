---
description: "The nightskill command line: start and control runs, inspect cost, test generated tools and install skills."
---

# Command line

```text
nightskill learn APP [--budget USD] [--follow]   start a run and open the live page
nightskill learn URL --lite [--show-browser]     web apps without Docker, all in this process
nightskill demo [--headless]                     the example CRM, a browser slot and its learned tools, no Docker
nightskill runs | status RUN | cost [RUN]        inspect runs and spend
nightskill pause | resume | step | stop RUN      control a run (resume also works after a restart)
nightskill speed RUN 2 | budget RUN 1.00         playback speed, raise the budget
nightskill generate RUN                          re-run generation for a run
nightskill repair APP [--tool T] [--lite]        relearn and retest the tools that stopped working on the app
nightskill test APP [--e2e]                      run the generated tests on this machine
nightskill install-skills APP [--agent A]        copy skills to claude, codex, gemini, copilot or all (asks first)
nightskill hub | install APP [--agent A]         apps already learned, and their skills and MCP server
nightskill memory l0 | search Q | grep P | promote | approve ID | reject ID
nightskill providers | doctor | hello            check providers, services, slots and tracing
nightskill daemon [--port 7101] [--host 0.0.0.0] serve this machine's desktop as a slot (Windows, macOS, Linux)
nightskill daemon --web-only                     serve a browser slot for web apps only
nightskill access URL                            open a web app locally and get past certificate errors, bot checks
                                                 and overlays (spend capped by NIGHTSKILL_GLOBAL_MAX_USD)
nightskill captcha URL [--record DIR]            open a page locally and solve its CAPTCHAs
nightskill session export URL [--cdp ADDR]       save a site's login from your running Chrome
nightskill session list | delete HOST            saved sessions (sites and counts, never values)
nightskill credentials set URL --user NAME       save a site's login (the password is asked without echo)
nightskill credentials list | delete HOST        saved logins (sites and user names, never passwords)
nightskill login URL                             log in once from the terminal, 2FA included; saves the session
```

`learn --lite` continues the app's last run when it did not finish (Ctrl-C, a crash); `--new` starts over.
`repair` is explained in [When the app changes](outputs.md#when-the-app-changes).

`access`, `captcha`, `session`, `credentials` and `login` are explained in [Hard to reach web apps](web-apps.md).

The CLI talks to the API over HTTP, so it works the same on the host and inside the containers
(`docker compose exec api nightskill runs`). `learn --lite` is the exception: it starts its own embedded
Postgres, API and browser slot, see [Try it without Docker](getting-started.md#try-it-without-docker-web-apps).

## When something fails

Every failure is printed as two lines: what happened, and what to do about it.

```text
error  Cannot reach the nightskill API at http://localhost:8000.
fix    Start it with `docker compose up`, or learn a web app without Docker: nightskill learn URL --lite.
```

A missing extra names the `pip install` that adds it, a busy port names the option that moves it, and an error
of the API names the command that helps (`nightskill runs` for an unknown run). Set `NIGHTSKILL_DEBUG=1` to see
the full traceback of an unexpected failure.
