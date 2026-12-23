---
description: "Use the apps nightskill learned from Slack or WhatsApp, in your own words. Start runs, hear when they finish and approve tool calls."
---

# Slack and WhatsApp

Use the apps nightskill learned from your phone. `nightskill chat serve` answers messages in Slack and WhatsApp: it does
what you ask with the learned tools, starts runs and tells you when they are done, and asks you there when a tool needs
your approval.

```text
you        @nightskill learn crm 0.5
nightskill Started run crm-a1b2 for crm (budget $0.50) on this computer, without Docker. I will tell you when it is done.
nightskill Run crm-a1b2 (crm): done, $0.41, 12 verified tools: crm_add_contact, ...
you        write Ada that the offer is ready
nightskill Running crm_send_mail(to="Ada", text="The offer is ready")
nightskill This waits for your approval:
           f8b783  crm  crm_send_mail {"to": "Ada", "text": "The offer is ready"}  (this tool acts for real: it presses 'Send')
           Reply approve f8b783 or deny f8b783
you        approve f8b783
nightskill Approved crm_send_mail. Running it now.
nightskill I wrote Ada that the offer is ready.
```

## In your own words

A message that is not a command below is a request. A small model picks the learned tool for it and its arguments, one call
at a time, and answers in your language; "and Bob too" refers to what you wrote before. The tools run on the computer the
server runs on, in the apps as they are signed in there. A request makes at most 8 calls and stops at $0.05 for the model
(`NIGHTSKILL_CHAT_MAX_USD`; the model is the role `assistant` in [`config/models.yaml`](models.md)).

**A tool that sends or deletes runs without a second question**, as it does when your coding agent calls it, because you
asked for it. In a chat the model reads what you typed on a phone, so you may want to see the recipient and the text first:

```bash
nightskill policy crm --mode ask-outward        # sending, posting and buying wait for approve ID
nightskill policy crm --mode ask-destructive    # deleting too
```

## Commands

| command | what it does |
|---|---|
| `tools`, `tools APP` | what is learned on this computer |
| `run TOOL NAME=VALUE` | call one tool as it is, without a model: `run todo_add title="Buy milk"` |
| `learn APP [BUDGET] [TASK]` | start a run, for one task (`learn todo 0.3 add a task`) or the whole app; you get a message when it is done |
| `runs`, `status RUN` | the latest runs, or one run |
| `approvals`, `approve ID`, `deny ID` | tool calls waiting for you, when your policy asks ([Safety and approvals](safety.md)) |
| `heal APP` | test the tools of APP and repair the broken ones; the result comes when it is done |
| `qa URL` | look for bugs in a web app ([QA mode](qa.md)) |
| `hub`, `search WORDS` | apps already learned |

Try them without any platform: `nightskill chat try "approvals"`, `nightskill chat try "add milk to my list"`.

## Who can use it

Nobody, until you say so. Put the Slack user ids or WhatsApp numbers in `NIGHTSKILL_SLACK_ALLOWED_USERS` and
`NIGHTSKILL_WHATSAPP_ALLOWED_NUMBERS` (comma separated). Someone not on the list gets the exact line to add, so you
can copy their id from the bot's answer. Whoever is on it can use every app learned on that computer, signed in as you, so
name only people you would let sit at it. Every webhook is checked against the platform's signature (Slack's signing
secret, Meta's app secret) before anything runs, and a Slack request older than five minutes is refused. A
message is acted on once, and not at all when WhatsApp delivers it more than 15 minutes late.

## Run the server

```bash
nightskill chat serve                     # http://127.0.0.1:8787
```

Slack and Meta need an HTTPS address that reaches it: a reverse proxy on your server, or a tunnel (for example
`cloudflared tunnel --url http://localhost:8787`). Nothing else has to run: `learn` works as `nightskill learn APP --lite` on the
machine the server runs on, one app at a time (`pip install "nightskill[lite]"`, and a model key in `.env`). When the
nightskill API runs there (`docker compose up`) or `NIGHTSKILL_API_URL` names one, the runs start in it instead. Nobody is
at the terminal to answer a question, so sign in to an app beforehand
([`nightskill credentials set`](web-apps.md)). Approvals and `heal` work on the apps of that machine.

When an answer does not arrive, the server's log says why and what to do: an expired token, a missing scope, a channel
the bot is not in. The tokens are also checked when the server starts.

## Slack

1. Create an app at api.slack.com/apps ("From scratch").
2. **OAuth & Permissions**: add the bot scopes `app_mentions:read`, `chat:write`, `im:history` and `commands`, then
   install it to your workspace. Copy the **Bot User OAuth Token** to `NIGHTSKILL_SLACK_BOT_TOKEN`.
3. **Basic Information**: copy the **Signing Secret** to `NIGHTSKILL_SLACK_SIGNING_SECRET`.
4. **Event Subscriptions**: on, with the request URL `https://YOUR-HOST/slack/events`; subscribe to the bot events
   `app_mention` and `message.im`.
5. **Slash Commands** (optional): `/nightskill` with the URL `https://YOUR-HOST/slack/command`.
6. **App Home**: allow messages to the app, to DM it.
7. Set `NIGHTSKILL_SLACK_ALLOWED_USERS` (your member id: your profile, "Copy member ID"), and
   `NIGHTSKILL_SLACK_NOTIFY_CHANNEL` (a channel id the bot is in) to hear about approval requests.

## WhatsApp

It uses the WhatsApp Business Cloud API of Meta.

1. Create an app at developers.facebook.com (type Business) and add the **WhatsApp** product.
2. In **WhatsApp, API Setup**: copy the **Phone number ID** to `NIGHTSKILL_WHATSAPP_PHONE_NUMBER_ID` and a token
   (a permanent one from a system user for long use) to `NIGHTSKILL_WHATSAPP_TOKEN`.
3. In **App settings, Basic**: copy the **App secret** to `NIGHTSKILL_WHATSAPP_APP_SECRET`.
4. Choose a long random string for `NIGHTSKILL_WHATSAPP_VERIFY_TOKEN`.
5. In **WhatsApp, Configuration**: the callback URL `https://YOUR-HOST/whatsapp/webhook` with that verify token, and
   subscribe to the `messages` field.
6. Set `NIGHTSKILL_WHATSAPP_ALLOWED_NUMBERS` (with the country code, no `+`), and `NIGHTSKILL_WHATSAPP_NOTIFY_TO`
   to get the approval requests.

Every variable is listed, commented out, at the end of `.env.example`.
