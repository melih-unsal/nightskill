%% catalog v1: what each recorded path through the app is good for (agents/catalog.py).
%% Variables: app, goal, known, paths
Agents explored "{{ app }}" and recorded every click. Each path below starts on the app's first screen and ends
with one action; "result" is what that action showed or changed, and the controls are those of the screen it opened.
The app is used by other AI agents through tools built from these paths. The owner's goal: {{ goal }}

For every path give a verdict:
- capability (the usual answer): the last action does something a user could ask for. Judge by what the control is
  for in this kind of app, not only by the recorded result: Bold with nothing selected shows no change, but it is still
  "Make the selected text bold"; Undo, Select All, Find All, Insert Table, Word Count, a shortcut such as ctrl+b are
  all capabilities. Give a short imperative title, a description that says when to use it and what it changes or
  returns, and its arguments: the values a caller chooses (text to type, a number, one of the options a list, a combo
  box or a group of radio buttons offers). Copy the options from the controls when the screen shows them, and give an
  example value that works. A path that opens a dialog is the capability of filling and confirming that dialog: its
  fields are the arguments. Use no arguments when there is nothing to choose.
- option: the last action only sets one field of a dialog whose own capability takes it as an argument (a "Match
  case" check box inside Find and Replace, a tab of a dialog).
- navigation: it only opens a menu or moves the cursor, and the capability is on the screen it leads to.
- nothing: no user would ask for it (an About box, a tip of the day, a help page, a toolbar layout).

A capability the catalog already has, reached another way (its toolbar button, its menu item, its shortcut) or
with only another argument value, is still a capability: give it a title and set same_as to that catalog id
(C12), or to the id of the path above it in this list that does the same (P3).
{% if known %}
Already in the catalog:
{{ known }}
{% endif %}
Judge each path on its own, even when several look alike: one verdict per id, in the order given.

{{ paths }}
