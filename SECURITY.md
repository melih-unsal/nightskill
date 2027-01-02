# Security

nightskill clicks and types for you, and its learned tools run on your computer. This page says what it can do, what it
trusts, what it refuses, and what is still open.

## Report a security hole

A bug, a question or an idea belongs in an [issue](https://github.com/melih-unsal/nightskill/issues), where everybody can see it and help.

Only for a hole that somebody could use against the people who run nightskill, such as a way to read their logins, please write to
melihunsal.ai@gmail.com first, with the steps. In an issue everybody would know of it before there is a fix. Once the fix is out it is
told in the open, with your name if you like. Only the newest release gets fixes.

## What it can do

- **The tools of an app act as you.** A tool can do what you can do in that app: send, delete, buy. Your agent decides when to
  call it, and nobody asks you a second time. `nightskill policy APP --mode read-only` or `--deny "*_send"` hold tools back, and
  `nightskill audit APP` shows every call. [Safety](docs/safety.md) has the details.
- **A desktop app runs with your rights.** On Linux it runs on a private desktop with a HOME of its own (`--private`, the default
  of the learned tools). That keeps it off your screen and out of your settings. It is no sandbox: the app can still read your
  files. `--sandbox` runs it in a container, which can not.
- **On your own screen** (Windows, macOS, or `nightskill daemon` without `--private`) a tool works in the app that you see. It may
  close and start that app to begin clean, so save your work first.

## What it does not trust

| From | What happens |
|---|---|
| A hub app | It is data. The Python that comes with it is thrown away and written again on your computer from that data, with your version of nightskill. When its start needs more than starting the program, `nightskill install` shows the commands and asks |
| The link of a job | It is data too, and checked as such. You see its steps before the first run. It carries no login, and a login of yours goes only into a field of the site it was saved for |
| Text that a model wrote | It can end up in a tool's description, never as code: every server is read before it is written to disk and refused if it holds more than its tools |
| A web page in your browser | It cannot use the daemon or the API on this computer: requests from other sites, or by a foreign name, are refused. Both listen on 127.0.0.1 unless you say otherwise. `NIGHTSKILL_DAEMON_TOKEN` adds a token |
| A site with a wrong certificate | It is not opened. `record` and `qa` make an exception for addresses of your own network |

## Logins

A password that you save is kept in a file that only your user can read (`0600`), not encrypted. It is typed into the login form of
its own site and goes to no model, log or list. The browser session after a login is kept the same way. Remove them with
`nightskill credentials delete SITE` and `nightskill session delete SITE`. The desktop app uses the safe of the operating system for
your AI key.

## What is still open

- **What an app shows can talk to your agent.** A tool returns text from the app: an email, a web page, a file name. If somebody
  wrote instructions in it, your agent reads them. Hold back the tools that send or delete when an agent works on text of strangers.
- **The words of a hub app are the words of its contributor.** They are reviewed by hand before a merge, and your agent reads them as
  the description of a tool.
- **The start commands of a hub app are shell commands.** They are shown, not confined.
- **While it learns**, screens and texts of the app go to the model provider that you chose. Learn with example data, not with secrets.
- **The UI and the API of the Docker stack have no login.** They are for one person on one computer.

## What it sends

The command line has no telemetry. It counts nothing and has no number for you. These are the only places it talks to by itself:

| When | Where |
|---|---|
| Learning, repairing, a request in your own words | the model provider whose key you gave |
| Learning an app | a web search for the app's name and your tasks. `--no-research` leaves it out |
| Learning an app that you only name | addresses such as `https://NAME.com`, to see whether it is there |
| Learning a Java app on Linux | launchpad.net, for the package that makes its controls readable, when it is missing |
| `copilot on`, `watch` | your model provider, or Claude through your own Claude Code login, for the steps of your sessions |
| a request to Claude Code while `copilot` is on and a larger model works | Claude (Haiku) through your own Claude Code login, which can only read and search in the project. `copilot no-ahead` leaves it out |
| `hub`, `install` | GitHub, for the files of the hub |
| Setup | PyPI and the download server of Playwright, for packages and the browser |

A learned tool or a saved job talks to its app and to nobody else. When a step of a job in a website no longer works, a small model
looks at the page if you gave a key; `--no-model` turns that off.

The desktop app and the web app count how they are used only after you say yes, and Settings turns it off again.
[Privacy](docs/privacy.md) lists every number.

## How this was checked

[tests/test_plain_tools.py](tests/test_plain_tools.py), [tests/test_local_only.py](tests/test_local_only.py),
[tests/test_site_login.py](tests/test_site_login.py) and [tests/test_quiet.py](tests/test_quiet.py) hold the cases above, each as the
attack it stops. For what is sent, `nightskill demo`, a learned server and a form in the browser were run under `strace` in December
2026: none of them opened a connection to another computer.
