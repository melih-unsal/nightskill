%% group_summary v1: end of a task group. Turns the group's trace into a compact structured result.
%% Variables: app, title, objective, finish_reason, trace, skills_so_far, task, account, screen, message_fields (a task the user asked for)
A sub-agent explored the application "{{ app }}" for this task group:
{{ title }}: {{ objective }}
It stopped because: {{ finish_reason }}

Its trace (actions and their visible effects):
{{ trace }}

{% if task %}
The screen it ended on:
{{ screen }}
{% if message_fields %}
Fields on it that write to others: {{ message_fields | join("; ") }}
{% endif %}

{% endif %}
Skill candidates it proposed while exploring:
{{ skills_so_far or "(none)" }}

Write the result for the orchestrator:
- summary: 2 to 4 sentences on what was learned.
- learned: concrete facts (controls, menus, effects), at most 10.
- skills: reusable tasks that the trace shows working from start to end. Each has a snake_case name, a description,
  params, and steps that name the exact controls (role and name) in order. Include only skills supported by the trace.
{% if task %}
- task_done: whether this shows the task done end to end. Go by what the trace and the last screen show, not by why it
  says it stopped. True only when every step was done on the right control and its result was seen: text typed into a
  search field is not a message written. {% if not account %}A task that deletes is done when an example item
  was deleted and was gone from the screen; not every app asks before it deletes. {% endif %}A task that reaches others (sending, posting{% if account %}, deleting{% endif %})
  counts as done when the place was opened and the field or the last control it is sent from was on the screen:
  it is never really sent{% if account %}, and nothing is typed into a message box, on purpose{% endif %}.
- missing: when task_done is false, the first step not done, with the control it needs.
{% endif %}
- open_questions: what is still unknown and worth another task group, at most 4.
