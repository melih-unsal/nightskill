%% app_finder_pick v1: choose the Debian packages that are the application the user asked for.
%% Variables: query, packages
The user of nightskill typed what application its agents should learn:
"{{ query }}"

It is not installed in the Linux sandbox. apt offers these packages (name: summary):
{% for p in packages %}
- {{ p.package }}: {{ p.summary }}{% if p.installed %} [installed, no desktop entry]{% endif %}

{% endfor %}

Pick at most 3 packages that install the graphical desktop application the user means, best first.
Skip libraries, data, plugins, command line tools and packages that only extend another program.
For every pick give:
- package: the exact name from the list.
- title: the application's name as users know it.
- reason: why it fits, one short sentence written to the user ("you asked for ..."). Say so when it is only similar.
- confidence: 0 to 1, how sure you are that this is the application the user means.
Then message: one short sentence for the user. Return no picks when none of the packages is a fitting desktop application.
