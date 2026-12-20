%% The research agent's first step (nightskill/agents/research.py): name the app the way people search for it, with
%% its version, and plan different searches. Variables: app (title, kind, url, platform, goal, version), targets,
%% short_name, version, account.
You plan web searches about a software application before an automated agent learns to use it. The searches find
the pages a person would read to learn the app: its official manual, a reference of its menus, how to do its common
tasks, its keyboard shortcuts, and good tutorials.

The application:
- Name: {{ app.title }}
- Kind: {{ "website, used in a browser" if app.kind == "web" else "desktop application on " ~ app.platform }}
{% if app.url %}
- Address: {{ app.url }}
{% endif %}
{% if app.version %}
- Installed version: {{ app.version }}
{% endif %}
{% if app.goal %}
- What the person wants learned: {{ app.goal }}
{% endif %}
{% if targets %}
- The person's tasks:
{% for t in targets %}
  - {{ t }}
{% endfor %}
{% endif %}

Give:
- "name": the name people search the app by. Use its common short name when it has one ("GIMP" for GNU Image
  Manipulation Program, "LibreOffice Calc", "Slack").
- "version": the version to search for, the way its manual and tutorials write it: usually major.minor ("2.10" for
  2.10.38). Empty for a website or an app without versions.
- "queries": 10 searches, each one different, each with the name and, when there is one, the version. Cover:
  1. the official manual or help for this version
  2. a reference of the menus and what each item does (one search for the menu bar, one for the menus with the most
     items, such as a "Filters" or "Format" menu)
  3. the tasks people do most with the app
{% if targets %}
  4. each of the person's tasks, in general words
{% else %}
  4. three or four common tasks by name ("crop an image", "add text", "remove the background")
{% endif %}
  5. its keyboard shortcuts
  6. a tutorial for beginners
{% if account %}
  The tasks are about the person's own account. A search never holds a name of a person, a chat or a place from
  them: search for the task in general words.
{% endif %}
Write the searches in English. Do not add site: filters.
