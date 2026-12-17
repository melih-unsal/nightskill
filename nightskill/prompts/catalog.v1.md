%% catalog v1: what each recorded path through the app is good for (agents/catalog.py).
%% Variables: app, goal, paths
Agents explored "{{ app }}" and recorded every click. Each path below starts on the app's first screen and ends
with one action; "result" is what that action showed or changed, and the controls are those of the screen it opened.
The app is used by other AI agents through tools built from these paths. The owner's goal: {{ goal }}

For every path give a verdict:
- capability: a user could ask for this ("Make the selected text bold", "Insert a table with N rows and M columns",
  "Count the words of the document"). Give a short imperative title, a description that says when to use it and what
  it changes or returns, and its arguments: the values a caller chooses (text to type, a number, one of the options a
  list or a combo box offers). Copy the options from the controls when the screen shows them, and give an example
  value that works. A path that opens a dialog is the capability of filling and confirming that dialog: its fields
  are the arguments. Use no arguments when there is nothing to choose.
- navigation: it only opens a menu or moves to another screen, and the capability is on the screen it leads to.
- nothing: it does nothing a user would ask for (an About box, a tip, a toolbar layout, a help page).

Judge each path on its own, even when several look alike: one verdict per id, in the order given.

{{ paths }}
