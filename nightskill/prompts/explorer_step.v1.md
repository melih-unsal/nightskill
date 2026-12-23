%% explorer_step v1: the user message of one explorer decision. Variables: ..., todo and dangerous_known (may be empty),
%% task (a group of a run for the user's targets), message_fields (own account: where a task that sends ends),
%% last (the controls a delete task ends at, never pressed; may be left out),
%% rules (the sentences of the app's goal that forbid something; may be empty).
Task group {{ group_key }}: {{ title }}
Objective: {{ objective }}
Step {{ step }} of at most {{ max_steps }}.
{% if rules %}

The user's rules for this app (they come before the objective; never plan an action that breaks one):
{% for r in rules %}- {{ r }}
{% endfor %}{% endif %}
{% if task %}

This group does a task the user asked for, end to end. Do the whole sequence even on a screen other agents already
explored: press controls again as the task needs (earlier tries by other agents do not count for this task), never
backtrack before it is done, and do not explore anything the task does not need. Plan the steps this screen has the
controls for; the next screen gets its own decision. When the result shows on the screen, add one short observation with the controls you used and the
result, and plan `finish`; do not press anything again once the task is done.
{% endif %}
{% if last is defined and last %}

On this screen, the controls that would do it for real: {{ last | join("; ") }}.
This is where the task ends: one of them must not be pressed, and nothing is added to be deleted. Write the observation with the role
and name of the control, the row or page of the item it belongs to, and how you got there, and plan `finish`.
{% endif %}
{% if message_fields %}

On this screen, the fields that write to others: {{ message_fields | join("; ") }}.
If the task is to write or send something here, this is where it ends: check that the place is the one the task
means, write the observation with the controls you used, and plan `finish`. Do not click or type into the field.
{% endif %}

Relevant memory (L1, from earlier runs and other agents):
{{ l1 }}

Recent steps (oldest first):
{{ recent }}

Known screen: {{ known }}
{% if todo %}

Your todo list (untried menus, tabs and buttons of the screens you saw; you work through it after your plan):
{{ todo }}
{% endif %}

{% if dangerous_known %}
Already known to be dangerous (never plan them, and do not list them under dangerous again): {{ dangerous_known }}

{% endif %}
Current screen ({{ perception }}):
{{ screen }}
{% if tool_results %}

Results of the tools you asked for:
{{ tool_results }}
Now decide the actions for this screen (do not ask for the same memory or vision again).
{% endif %}
