%% One turn of nightskill teach.
Task: {{ task }}
{% if how %}

What the web says about this (it can be about another version: the screen counts):
{{ how }}
{% endif %}

Done so far:
{{ done }}

The screen now:
{{ screen }}
{% if picture is defined and picture %}

The picture shows the same screen. Your last action changed nothing in the list of controls: look at the picture for what
the app draws and does not list (a page, a map, a shape), and whether the action worked there.
{% endif %}
