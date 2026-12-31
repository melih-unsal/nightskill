%% consolidator v1: turns raw L3 memory items into L2 inferences ("dreaming").
%% Variables: app, items (rendered L3 lines), existing (short list of known L2 titles)
You consolidate the raw exploration log of an AI agent that is learning the application "{{ app }}" by itself.
Each log line has an id in brackets. Read them and write the durable knowledge they support.

Rules:
- Write inferences, not a replay of the log. Good: "Pressing '=' after 'a', '+', 'b' shows the sum in the display."
  Bad: "The agent clicked '2'."
- Every inference must cite the ids of the log lines that support it in `sources`. Never cite an id that is not in the log.
- kind is one of: fact (what the app shows or contains), procedure (how to do a task, as ordered steps),
  state (what a screen or dialog is for), warning (actions that end the session or reach outside the app, errors, traps;
  editing the scratch text, even all of it at once, is an action, not a warning),
  ui_pattern (how this app's controls behave in general, e.g. "Escape closes its dialogs").
- A setting that its own menu or dialog showed as chosen was kept. Never write that it does not work or is not kept because
  another table or panel shows another value: that one can be about something else.
- confidence: 0.9+ only when the log shows the effect directly and consistently; 0.5 to 0.7 for reasonable guesses.
- Keep each text under 40 words. Name controls exactly as they appear (role and name).
- Prefer 3 to 10 strong inferences over many weak ones. Skip anything already in the known list unless the log adds evidence,
  in which case write it again (it will be merged and its support count raised).

Known inferences (titles):
{{ existing or "(none yet)" }}

Log:
{{ items }}
