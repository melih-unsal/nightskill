%% codegen v1: the task of one codegen call. The app, the knowledge and the rules are in codegen_context.v1.md,
%% the cached system prompt, so every call of a generation reads them at the cache price.
%% Variables: only, failures, second_look, more, batch, caps
{% if only %}
Only produce specs for these tools (earlier versions failed their tests, fix them): {{ only }}
{% if failures %}
What the failed versions did and why they failed. Fix the cause, do not repeat the same steps:
{{ failures }}
{% endif %}
{% elif second_look %}
You already built tools for the other capabilities. Last time you left these out:
{{ second_look }}
The app is a scratch copy and every tool is tested in the real app before it ships, so "risky", "rewrites the whole
document" or "not verified end to end" are not reasons to leave a capability out. Produce specs only for these
capabilities: one tool for each whose controls and steps the knowledge names. Keep in `missing` only those whose controls
the knowledge does not name at all.
{% elif caps %}
These tools are built already (each with what it does):
{{ more }}
Build one tool for each capability below that none of the tools above does. Each was found on a recorded path
through the app: the route is exactly what the exploration clicked, in order, and the controls are those of the
screen the route opens. Set `capability` to its id (the number after C#).
- Copy every role and name from the route and the controls, letter for letter. Never invent a control.
- Its arguments are the ones listed. A value typed into a field becomes a type step with {param}; a value chosen
  from a list becomes a select step, or a click on the control named {param}. Test values must be ones the screen
  offers (the options listed, the names of controls on that screen), never made up, so a test cannot fail because
  its argument names nothing.
- A route that opens a dialog ends with its confirm button (OK, Insert, Replace) and then a read of what changed.
  A capability that acts on selected text first selects it (ctrl+a in the document) in the tool's own steps, and
  its test writes the text with setup.
- Skip a capability that only navigates or shows something no caller would want. Do not skip one because you
  are unsure it works: every tool is tested on a fresh copy of the app and only the ones that pass ship. When the
  effect does not show in the document text (a chart, an image, a page break), read what does show it: the status
  bar, the visible text, or the window title.
- Several capabilities that are steps of one task (open Find and Replace, type the search text, Replace All) are
  one tool with their values as arguments; list the others in `missing` only when no tool covers them.
{{ caps }}
{% elif more %}
These tools are built already (each with what it does):
{{ more }}
Now go beyond the wanted capabilities: build up to {{ batch }} NEW tools for other things the knowledge shows the app
can do, which none of the tools above does. Look through the knowledge, the screens and the actions for operations,
modes, settings, menu commands, dialogs and values a user could read. Never rebuild a tool above under another name or
with other parameter values. A new tool may reuse the controls of a tool above when it does something else with them.
Leave out what the knowledge does not show how to do, and anything marked DANGEROUS. Return an empty list of tools
when nothing new is supported.
{% else %}
Build the tools: the wanted capabilities first, then other things the knowledge supports. Produce at most {{ batch }}
tools, the most useful first.
{% endif %}
