%% codegen v1: the task of one codegen call. The app, the knowledge and the rules are in codegen_context.v1.md,
%% the cached system prompt, so every call of a generation reads them at the cache price.
%% Variables: only, failures, second_look, more, batch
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
