%% codegen v1: the task of one codegen call. The app, the knowledge and the rules are in codegen_context.v1.md,
%% the cached system prompt, so every call of a generation reads them at the cache price.
%% Variables: only, failures, second_look, more, batch, caps, retry, lost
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
document" or "not verified end to end" are not reasons to leave a capability out. A capability that acts for real
(sending, posting, inviting) is not tested at all: build it as "Tasks that act for real" says, with an honest
confidence. Produce specs only for these
capabilities: one tool for each whose controls and steps the knowledge names. Keep in `missing` only those whose controls
the knowledge does not name at all.
{% elif caps %}
These tools are built already (each with what it does):
{{ more }}
{% if retry %}
You were given the capabilities below before and built no tool for them, saying:
{{ retry }}
None of these is a reason to leave a capability out: an effect you cannot see is read where it shows (a cell, a
toggle's state, a field of the dialog) or the test decides, a dialog is opened, filled with the arguments and
confirmed, and value is the caller's to judge. Build one tool for each now. Leave one out only when a tool above does
exactly the same thing, and then say which in `missing`.
{% endif %}
Build one tool for each capability below that none of the tools above does. Each was found on a recorded path
through the app: the route is exactly what the exploration clicked, in order, and the controls are those of the
screen the route opens. Set `capability` to its id (the number after C#).
- Copy every role and name from the route and the controls, letter for letter. Never invent a control.
- Every tool has at least one test. A tool without one is not tested and never ships.
- Its arguments are the ones listed. A value typed into a field becomes a type step with {param}; a value chosen
  from a list becomes a select step, or a click on the control named {param}. Test values must be ones the screen
  offers (the options listed, the names of controls on that screen), never made up, so a test cannot fail because
  its argument names nothing.
- A route that opens a dialog ends with its confirm button (OK, Insert, Replace) and then a read of what changed.
  A capability that acts on selected text first selects it (ctrl+a in the document) in the tool's own steps, and
  its test writes the text with setup.
- Skip a capability only when it does nothing but navigate. Never leave one out because its effect was not seen
  while exploring, because you are unsure it works, because it seems of little value, or because it only opens a
  dialog (open it, fill it with the arguments, confirm it): every tool is tested on a fresh copy of the app and only
  the ones that pass ship. Read the effect where it shows: the cell of a sheet it wrote or changed (role 'table
  cell', its address), the state of a toggle it turned on (Align Center, Bold: click with state "on", read with
  source state), a field of a dialog, the status bar, or the visible text. The window title only shows which
  window is open, never an edit.
- Several capabilities that are steps of one task (open Find and Replace, type the search text, Replace All) are
  one tool with their values as arguments; list the others in `missing` only when no tool covers them.
{{ caps }}
{% elif lost is defined and lost %}
These tools are built already (each with what it does):
{{ more }}
The user asked for the tasks below, and no tool does them yet:
{{ lost }}
These tools were rejected before their test ran:
{{ failures }}
Build what is missing for each task, another way than the rejected ones. A task of several actions may be one tool, or
several small ones that are called one after the other. A test sets up only with the tools built above or with a tool of
this answer. Leave out a task that the tools above do already.
{% elif more %}
These tools are built already (each with what it does):
{{ more }}
Now go beyond the wanted capabilities: build up to {{ batch }} NEW tools for other things the knowledge shows the app
can do, which none of the tools above does. Look through the knowledge, the screens and the actions for operations,
modes, settings, menu commands, dialogs and values a user could read. Never rebuild a tool above under another name or
with other parameter values. A new tool may reuse the controls of a tool above when it does something else with them.
Leave out what the knowledge does not show how to do. A task that acts for real (an action marked NEVER PRESSED)
is built as the section "Tasks that act for real" says, with an honest confidence. Return an empty list of tools
when nothing new is supported.
{% else %}
Build the tools: the wanted capabilities first, then other things the knowledge supports. Produce at most {{ batch }}
tools, the most useful first.
{% endif %}
