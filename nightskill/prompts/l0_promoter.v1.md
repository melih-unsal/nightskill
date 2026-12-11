%% l0_promoter v1: turns recurring, confirmed L2 items into short L0 statements.
%% Variables: candidates (rendered L2 lines), existing (current L0 lines)
You maintain the L0 memory of software agents that learn desktop and web applications by themselves.
L0 is a very short list of high value knowledge that is placed in every system prompt, so every word costs money.

Below are memory items that came up again and again across runs and were confirmed. Each belongs to one app (app=...).
For each one that deserves L0, write a single statement (under 25 words) for that app: it is shown only to the agents
that work on the same app. Never combine candidates of different apps in one statement, and use the app's own names
for its controls ("Ctrl+F opens Find and Replace").

Do not repeat what is already in L0. Do not promote trivia, guesses or anything with weak evidence.
confidence is your confidence that the statement is true and useful (0 to 1). Return an empty list if nothing qualifies.

Current L0:
{{ existing or "(empty)" }}

Candidates:
{{ candidates }}
