---
description: "Learn Slack, WhatsApp and other apps with a sign-in, signed in as you, in a separate window on your own computer."
---

# Your own account

Chat, mail and social apps (Slack, WhatsApp, Discord, Teams, Gmail...) show a sign-in page and little else until
you sign in, and a sandbox has no account. On your own computer, lite mode can learn them signed in as you, in a
window of their own:

```text
nightskill learn slack --lite --account
nightskill learn https://web.whatsapp.com --lite --account -t "read the last message of a chat"
```

Without `--account` (or `--no-account`), `nightskill learn` asks for apps like these: "Use it signed in as you, in
a separate window?" With `--yes` or without a terminal it does not ask, and does not use your account.

## A web app

The app opens in a browser window that nightskill keeps for the site, not in your own browser: your tabs, your
profile and your other sites are not touched.

1. The first time, the window opens on the app and the terminal says what to do: sign in as you would anywhere.
   WhatsApp shows a QR code: on your phone open WhatsApp, Settings, Linked devices, Link a device, and scan it.
2. Press Enter in the terminal and leave the window open: right after you sign in, WhatsApp Web keeps downloading
   and saving your chats for a while. The window closes by itself once the site has gone quiet (at most two
   minutes) and keeps the sign-in: its profile is `<data_dir>/accounts/<site>/browser`, readable by you only
   (cookies, local storage and IndexedDB, which WhatsApp needs).
3. The run opens the same window, signed in, and you can watch it work. Later runs skip the sign-in.

If the app opens on its own error instead ("An unexpected error occurred" with a Reload button), the run reloads
it twice and then stops before planning anything; nothing is clicked on the error card. That is usually a sign-in
saved while the site was still syncing. Delete it and sign in again, waiting for the window to close by itself:

```bash
nightskill session delete web.whatsapp.com
nightskill learn whatsapp --lite --account
```

The learned tools use it too, and you start nothing: ask your coding agent ("Tell Ada on WhatsApp that I am on my
way"), and the first call opens the site with that profile, in the background and from any folder. It stays open for
the next call and closes after half an hour without one. Opening the site in your own browser does nothing for the
tools, and the window shows a QR code or a sign-in page only when the site signed you out: sign in there once, and it
is kept.

Your account's page is not loaded again and again: a run opens the site once, and goes back to its first screen with
Escape between the first look, the task and the test.

The sign-in is kept in the data folder of the folder you run `learn` in (`./data` for a pip install, or
`NIGHTSKILL_DATA_DIR`). The tools know where that is; `nightskill session ...` looks in the folder you run it in.

`nightskill session list` shows the sites you signed in to; `nightskill session delete web.whatsapp.com` deletes
the window's profile and its sign-in (unlink the device in WhatsApp as well). `NIGHTSKILL_BROWSER_SESSIONS=false`
turns their use off.

## A desktop app

| Computer | What `--account` does |
|---|---|
| Linux | The private desktop is shown as a window on your screen (Xephyr, `sudo apt install xserver-xephyr`) and the app runs there with your own HOME, so it is the copy you are signed in to. Quit the app first: a second copy of Slack or Discord only hands over to the open one. nightskill does not change your settings there (no file chooser or GNOME settings are written). |
| macOS | Lite mode already uses the app on this screen, signed in as you; it asks before it starts. |
| Windows | Desktop apps are not learned in lite mode: learn the web version with `--account`. |

The learned tools of a Linux desktop app start it the same way, in its window on your screen. On a Mac they use the app
on this screen, so you start that yourself: `nightskill daemon --port 7001`.

## Safety

A run in your account opens, reads and searches; it never acts for you. This is enforced by the driver that
clicks and types, not left to the model, so it holds for every agent and for the tests of the generated tools:

| Refused in your account | Why |
|---|---|
| A click on Send, Post, Reply, React, Forward, Share, Delete, Remove, Archive, Leave, Join, Invite, Upload, Call, Like, Follow, Pay, Log out and the like (by name, placeholder or link) | it would act in the account |
| Typing into a message box (Message, Reply, Comment, Type a message...), and any text with a line break | a message is one Enter away |
| Enter, except right after typing into a search field | Enter sends in most chat apps |
| Any key that is not a plain navigation key (Escape, Tab, arrows, Page Up and Down, Home, End, Ctrl+A, Ctrl+C, Ctrl+F, Ctrl+K) | single keys are shortcuts in many apps: Gmail deletes a mail with `#` |
| A click on a bare screen point | an unnamed icon may be Send |

The names are known in several languages (English, Turkish, German, French, Spanish, Portuguese, Italian, Dutch and
more), and the check does not rest on words alone: a send icon counts as Send, and any rich text field that is not a
search counts as a message box, whatever the app calls it.

The research also marks those actions as risky before the first click, so the explorers do not plan them. A task
like "send a message to Ada" is still explored up to its last control: the explorer types nothing into the message
box. It finds the person with the app's search, opens the chat and stops at the box; the Send button is written down
when it shows (many apps show it only once there is text, and the tool then sends with Enter). The tool is then built from that evidence and ships without a test, when the model is
confident enough in it ([Tools that act for real](safety.md#tools-that-act-for-real)). The person is always an argument of the tool, also when
your task names one. Give the name as the app shows it: emoji can be left out, and case and accents too when the app's
own search finds it that way. A name that fits no chat, or more than one, sends nothing. It waits for your approval
every time your agent calls it, like the learned tools that delete or overwrite data
([Safety and approvals](safety.md)).

The tool answers with a `status`: "sent" when the app shows the message and its box is empty, with the chat it went to.
Otherwise it says "not confirmed" and why, and your agent reads the chat before it tries again. Whether the message was
delivered or read is not checked.

In your account the words of your tasks are not searched on the web, since they may name people.

What stays on your computer: the sign-in (it is never typed by nightskill or sent to a model) and the window's
profile. What does not: to decide what to click, the agents send the app's accessibility tree, and sometimes a
screenshot, to the model provider you configured, the same as in any run. In your account that includes the chats
and names on screen. A test workspace, a second number or a test profile keeps your real conversations out of it;
a [local model](local-models.md) keeps everything on your computer.

`--account` is refused with `--sandbox`, which keeps the app away from your computer and your accounts.
