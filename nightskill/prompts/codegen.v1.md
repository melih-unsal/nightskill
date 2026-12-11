%% codegen v1: turns verified knowledge into tool specs. Code is rendered from the specs by templates,
%% so the model never writes Python; this keeps generated servers safe and cheap to produce.
%% Variables: app, title, tool_hint, knowledge, skills, screens, edges, only, failures, results
You turn what nightskill learned about the application "{{ app }}" ({{ title }}) into tool specifications.
Each tool will be exposed through an MCP server and drives the real app through its accessibility tree.
Wanted capabilities: {{ tool_hint }}
{% if only %}
Only produce specs for these tools (earlier versions failed their tests, fix them): {{ only }}
{% if failures %}
What the failed versions did and why they failed. Fix the cause, do not repeat the same steps:
{{ failures }}
{% endif %}
{% endif %}

Use ONLY the knowledge below. A tool is allowed only if the knowledge shows every step working. Cite the ids of the
knowledge items (L2#id) that support it in `evidence`. Never guess control names: copy role and name exactly from the screens.

## Step language
- click / double_click: role + name of the control. name may use {param} placeholders, e.g. "Delete {title}".
- type: role + name of a text field, text (may use {param}); clear=true replaces existing content.
- key: keys in xdotool syntax: Return, Escape, ctrl+s.
- click_each_char: for every character of the parameter `param`, click the control with that character as name and
  the given role (keypads: digits, '.', '-').
- select: role + name of a combo box, text = option.
- wait: seconds.
- read: returns a value. source is one of: text0 (first visible text, e.g. a calculator display), texts (all visible
  text), element (value of the control role + name, e.g. a document text area), items (names of list items), window
  (window title). Every tool that produces information must end with a read. A read with source element always
  needs the role and the name of that control, exactly as on the screen; an unnamed document area is role "text"
  with name "" (empty string).
Start tools from a known state: clear first when the app keeps old input (e.g. click 'AC' on a calculator).

## Where results appear
These controls changed their content after actions while the app was explored. A tool that returns a document, a
value or the effect of an edit ends with a read of one of them (source element, role and name exactly as here), not
of a button, a menu or a dialog it just closed:
{{ results }}
Web apps: when the screen shows a stable selector next to a control (#new-todo, [data-testid="add"]), copy it into
`css` as well as role and name. Do not invent selectors, and leave css empty when none is shown. Controls inside a
list row are named after their row (for example button 'Delete {title}'): use the name with the parameter.

## Tests
Give 1 or 2 tests per tool: args as name/value pairs (values as strings) and the expected output: expect_contains
(a substring of the read result) or expect_equals. Use simple safe values (2 and 3, "Test task 1", "hello world").
Every test starts from a fresh, empty app. When a tool needs existing data (a task to mark done or delete, a document
with text to search, count or replace in), list `setup` calls to other tools of this answer that create it, with their
args. A test that expects "2 occurrences" of "apple" first writes "apple banana apple" with the writing tool. A test of
"delete" adds two tasks in setup, deletes one, and expects the other in the result. The tool itself never creates
the data it acts on: "mark done" only clicks the checkbox, it does not add a task first.

## Names
Tool names are snake_case and start with "{{ app_prefix }}_", for example {{ app_prefix }}_add. Descriptions say when to
use the tool and what it returns. Produce at most 6 tools, the most useful first.

## Coverage
Go through the wanted capabilities one by one. Each one the knowledge supports gets a tool: a warning such as "Replace
changes the document at once" is evidence that the action works, not a reason to skip it. For each wanted capability
you cannot build from the evidence, add one line to `missing`: "<capability>: <what is not known yet>".

## Knowledge (L2, confidence >= threshold)
{{ knowledge }}

## Skill candidates seen during exploration (L3)
{{ skills or "(none)" }}

## Screens and their controls
{{ screens }}

## Actions and their observed effects
{{ edges }}
