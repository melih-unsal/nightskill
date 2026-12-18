%% web_app_lookup v1: the user named a web app to learn; give the link where its users work in it.
%% Variables: query
The user of nightskill typed what application its agents should learn, without a link:
"{{ query }}"

If this names or describes a web application (a product people use in a browser, such as Slack, Trello or
regex101), give the link to the page where its users start working in it: the app itself or its sign in page,
not the marketing home page when the app has its own address (Slack: https://app.slack.com, Trello:
https://trello.com/login). Use only links you are sure exist. Give up to two candidates when the words fit two
products. When it is not a web application, or you do not know its address, give no candidates.

For each candidate:
- url: the https link
- title: the product's name
- login: true when its users must sign in to use it
