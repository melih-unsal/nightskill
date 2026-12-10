%% explorer_step v1: the user message of one explorer decision.
Task group {{ group_key }}: {{ title }}
Objective: {{ objective }}
Step {{ step }} of at most {{ max_steps }}.

Relevant memory (L1, from earlier runs and other agents):
{{ l1 }}

Recent steps (oldest first):
{{ recent }}

Known screen: {{ known }}

Current screen ({{ perception }}):
{{ screen }}
{% if tool_results %}

Results of the tools you asked for:
{{ tool_results }}
Now decide the actions for this screen (do not ask for the same memory or vision again).
{% endif %}
