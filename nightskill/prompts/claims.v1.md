%% claims v1: what each tool says about itself next to what it was seen to do (generation/claims.py)
%% Variables: app, tools
Each tool below drives "{{ app }}" and passed its test. An agent chooses and trusts a tool by its description, so the
description may only promise what was seen or what the app's own words say. Read each one next to its steps and what
changed on the screen when it ran.

For every tool answer:
- ok: everything the description and the returned value promise is in the steps, in the app's own words or in what changed.
- fix: it promises more. Typical: how good the result is ("the best", "optimal", "correct", "clean") when the app only
  names a command; what the command takes care of or leaves out, when nothing showed that; that something is saved,
  sent or accepted when the app only took the entry; a value that is not in the answer. Give the description and the
  returned value again, in the same style and length, with only what holds. Name the app's command by its own name, so that
  the agent can judge it, and say what to read in the answer to see the effect. Add no advice, no guess about how the
  app decides, and no warning that the evidence does not show.

A test shows one case. Something it did not show is not false: take out a promise only when it is about quality, or about a
rule of the app that nothing here states. Keep what the arguments and the steps make plain.
One answer per tool, in the order given.

{{ tools }}
