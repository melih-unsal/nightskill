%% explorer_step v1: the user message of one explorer decision. Variables: ..., todo and dangerous_known (may be empty).
Task group {{ group_key }}: {{ title }}
Objective: {{ objective }}
Step {{ step }} of at most {{ max_steps }}.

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
