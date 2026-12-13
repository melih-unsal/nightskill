# autoclicker

Two modes in one tool:

- **`fixed`**: a classic autoclicker. Clicks at a fixed rate, at the cursor or at a set position, with a
  count or time limit. No model, no cost.
- **`ai`**: Claude Haiku looks at a screenshot and does a task you describe in plain words, for example
  "open the file menu and click Save as". It runs as a LangGraph loop: observe, plan, review, confirm, act.

## How it compares to the usual SourceForge and browser autoclickers

| | Typical autoclicker (SourceForge, Chrome extensions) | autoclicker `fixed` | autoclicker `ai` |
| --- | --- | --- | --- |
| Clicks at a fixed rate | yes | yes | no |
| Does a task it was not told the exact coordinates for | no | no | yes |
| Stops by itself | rarely | count, time, stop file, mouse to corner | step limit, stop file, `done`, `needs_human` |
| Asks before submitting, paying or deleting | no | n/a | no by default, runs on its own; `--ask` turns the prompt on |
| Stops for CAPTCHAs and human checks | no | n/a | yes, it never clicks them |
| Cost | none | none | one Haiku call with one screenshot per step |

The agent is deliberately not a bot-check bypass. When a screen shows a CAPTCHA, a Cloudflare or
Turnstile challenge, or any human verification, it does not click it. It ends the run at once and
writes the reason in the report, without waiting for anyone. This is enforced in code (`safety.py`),
not only in the prompt.

## Install

```bash
cd autoclicker
pip install -e ".[dev]"
export ANTHROPIC_API_KEY=...        # for `ai` mode; ANTHROPIC_APP_API_KEY also works
```

On Linux, pyautogui needs a running X session (`DISPLAY` set). Windows and macOS work with pyautogui
too, but this version was only tested headless (see Tests).

## Usage

```bash
# classic clicker: 10 clicks a second, 200 clicks, 20 percent random jitter
autoclicker fixed --interval 0.1 --count 200 --jitter 0.2

# click a fixed point 500 times, right button
autoclicker fixed --x 640 --y 360 --button right --count 500

# Haiku agent: plan and print steps without clicking anything first
autoclicker ai "open the Settings window" --dry-run

# Haiku agent for real. It runs on its own, with no questions asked
autoclicker ai "open the Settings window and go to Display"

# only if you want a yes/no prompt before risky steps (submit, pay, delete, send)
autoclicker ai "open the Settings window" --ask --max-steps 30
```

Stop a run at any time:

- create the file `autoclicker.stop` in the working directory (or pass `--stop-file`), or
- move the mouse into a screen corner (pyautogui failsafe, `fixed` mode), or
- press Ctrl+C.

Choose the model with `AUTOCLICKER_MODEL` or `--model`. The default is `claude-haiku-5-5`.

## How the agent loop works

```
observe -> plan -> check -> (run) act -> observe
                         -> (risky) ask a person -> act, or plan again if declined
                         -> (malformed) plan again with the reason
                         -> (human check on screen) end the run, status needs_human, no click
```

- **observe** takes a screenshot, scaled to at most 1280 px wide. Coordinates the model returns are
  mapped back to the real screen, so the model never needs the true resolution.
- **plan** sends the screenshot, the task and the last steps to Haiku. Haiku returns one structured
  `Step` (click, type, key, scroll, wait, done or needs_human). Nothing else is accepted.
- **check** rejects malformed steps (coordinates off the screen, empty text), stops on human checks,
  and marks steps that look like they submit, pay, delete or send.
- **ask** runs only with `--ask`. It shows the step and waits for `y`. Declined steps are reported back
  to the model, which is told to find another route. Without `--ask` risky steps run without a prompt,
  and each one is written to the report.
- **act** performs the step, or only records it in `--dry-run`.

Limits are checked at every turn: `--max-steps`, the stop file, and model or network errors (the run
ends with status `error` instead of retrying blindly).

## Project layout

```
autoclicker/
  actions.py   the Step model Haiku fills in, and its validation
  safety.py    human-check detection, risky-step detection, stop file
  planner.py   the Haiku call (ChatAnthropic with structured output)
  screen.py    pyautogui driver and a fake driver for tests and dry runs
  graph.py     the LangGraph state machine
  fixed.py     the classic clicker
  cli.py       `autoclicker fixed` and `autoclicker ai`
tests/         pytest, no display and no API key needed
```

## Tests

```bash
pytest
```

The tests use the fake driver and a scripted planner, so they run headless and need no API key. They
cover the safety rules, the graph paths (done, refused, declined, retried, max steps, errors, stop
file, dry run) and the fixed clicker's limits and jitter. The real Haiku call and the real mouse are
not covered by the tests; try them with `--dry-run` first.

## Known limits

- Typing uses pyautogui, which reliably types ASCII only. Other characters may be dropped.
- The agent is only as good as the screenshot. Small or dense UIs need a larger `--max-steps` and
  often a second try.
- Every `ai` step costs one model call with one image. Keep `--max-steps` low for simple tasks.
- Using an autoclicker on a service may break its terms of use. Check them before running an agent
  against a site you do not own.
