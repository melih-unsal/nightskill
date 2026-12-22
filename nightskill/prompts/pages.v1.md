%% pages v1: distils the notes (L2) about one screen of an app into its manual page (memory/pages.py).
%% Variables: app, title (the screen), old (the page so far, may be empty), notes (oldest evidence first),
%% related (newer procedures of other screens, may be empty), controls, effects (what actions did there; may be empty)
You keep the manual of the application "{{ app }}" that agents read before they use it. Write the page of this screen:
{{ title }}

{% if old %}
The page so far. Keep what still holds, word it better where you can, and add what the new notes say:
{{ old }}

{% endif %}
Notes about this screen, the oldest evidence first: a later note is newer evidence. Some are the same thing in other
words, and some are wrong, because the agents were still learning or their tools were worse then:
{{ notes }}

{% if related %}
Newer procedures of other screens (cite them when a task starts here and goes on there, they are not to be judged):
{{ related }}

{% endif %}
{% if controls %}
Controls seen on this screen: {{ controls }}

{% endif %}
{% if effects %}
What actions on this screen were seen to do (this happened, whatever a note says):
{{ effects }}

{% endif %}
Rules:
- Only what the notes and the observed effects support. Every how-to cites the ids of the notes it comes from.
- One how-to per task a user would ask for, with the shortest steps that were seen to work, in order, each naming the
  control with its role and exact name, letter for letter as in the controls and effects above (click tree item 'Notes',
  then push button 'Edit'). Put a value the user picks
  in braces: type {length} into spin button 'Length'. The confirming step (OK, Save) belongs to it.
- Where two notes disagree, the newer one or the observed effect is right. A step that newer evidence does without
  (a keyboard detour, an extra click) is left out.
- pitfalls: only what makes an agent fail here and what to do instead. Not "a click showed no visible change", which is
  true of most clicks, and not general advice.
- obsolete: every note that would now mislead an agent. It says that something does not work, is not listed or needs a
  detour (keys instead of a click, a retry), and a newer note or an observed effect shows the plain way works. This holds
  too when the rest of the note is still true: the how-to says that part. `by` is the id of the newer note, or 0 when an
  observed effect shows it. A note that is only less complete, or about something else, is not obsolete.
- Go through the notes that mention a detour or "no visible change" one by one before you answer.
- The summary names what can be done here and does not repeat the screen's name.
- At most 8 how-tos and 5 pitfalls. No filler: every word is read many times.
