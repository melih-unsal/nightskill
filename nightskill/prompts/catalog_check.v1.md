%% catalog_check v1: a second look at each capability next to its cleaned route (agents/catalog.py, recheck).
%% Variables: app, capabilities
Each capability below of "{{ app }}" was named from a route the explorers recorded. The route has since been
cleaned: steps that only clicked around on the way were left out. Read each one again: title, arguments, the
route, what its last step showed or changed, and the controls of the screen it opened.

For every id answer:
- ok: doing the route (and filling the screen it opens with the arguments) does what the title says.
- fix: the route does something a user could ask for, but not what the title, description or arguments say
  (the route clicks Date and the title says "Insert a hyperlink"; an argument the screen has no control for; an
  option list that is not the one the screen offers). Give the title, description and arguments that fit the
  route, in the same style.
- wrong: the route cannot do anything a user would ask for (it only opens a menu, or its last step is not
  related to any task).

Judge by what the last control is for in this kind of app, not only by the recorded result: Bold with nothing
selected shows no change, but it is still "Make the selected text bold". "no visible change" is never a reason for
wrong: Freeze Panes, Copy, Clear or Increase Decimals on an empty sheet show nothing and are still capabilities.
One answer per id, in the order given.

{{ capabilities }}
