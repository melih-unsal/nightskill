%% app_finder v1: the user typed what app to learn. Match it to an app the sandbox already has, or plan an apt search.
%% Variables: query, apps
The user of nightskill typed what application its agents should learn:
"{{ query }}"

Applications the Linux sandbox can already start (key: title, details):
{% for a in apps %}
- {{ a.key }}: {{ a.title }}{% if a.details %} ({{ a.details }}){% endif %}

{% endfor %}

Decide:
- match_key: the key of the listed application the user means, or null when none of them fits. A different
  program of the same kind is not a match when the user named a specific program ("gnumeric" is not
  LibreOffice Calc), but it is when the user only described a kind ("a spreadsheet").
- exact: true only when the user named that very application (its name, its title, or an obvious spelling of it).
- search_terms: when match_key is null, up to 4 short Debian package search terms (one to three words each)
  that find the application in apt, for example "spreadsheet" or "paint program".
- package_guesses: when match_key is null, up to 5 Debian package names that are likely the application,
  for example "gnumeric" or "kolourpaint". Only names you are fairly sure exist in Debian.
- goal: one or two sentences on what learning this application should cover (main window, menus, common tasks).
  Say not to change settings or delete data.
- tool_hint: the common tasks worth turning into tools, comma separated.
- note: one short sentence about your choice, written to the user ("you asked for ...").
