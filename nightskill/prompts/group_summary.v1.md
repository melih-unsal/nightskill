%% group_summary v1: end of a task group. Turns the group's trace into a compact structured result.
%% Variables: app, title, objective, finish_reason, trace, skills_so_far
A sub-agent explored the application "{{ app }}" for this task group:
{{ title }}: {{ objective }}
It stopped because: {{ finish_reason }}

Its trace (actions and their visible effects):
{{ trace }}

Skill candidates it proposed while exploring:
{{ skills_so_far or "(none)" }}

Write the result for the orchestrator:
- summary: 2 to 4 sentences on what was learned.
- learned: concrete facts (controls, menus, effects), at most 10.
- skills: reusable tasks that the trace shows working from start to end. Each has a snake_case name, a description,
  params, and steps that name the exact controls (role and name) in order. Include only skills supported by the trace.
- open_questions: what is still unknown and worth another task group, at most 4.
