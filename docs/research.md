---
description: "Before a learning run clicks anything, nightskill reads about the app on the web: what it is for, the tasks people do with it, and what must never be done for real."
---

# Research before clicking

A person who opens an app for the first time learns it much faster after reading what it is for. Once they know
it is a messenger, they look for how to send a message, change the profile photo and set a status, instead of
clicking every button to find out. nightskill does the same: before a learning run explores anything, a small
research agent searches the web for the app and writes a brief.

```text
nightskill research slack
nightskill research gimp -t "remove the background of a photo" -t "resize an image to 800 pixels wide"
nightskill research https://web.whatsapp.com --json
```

The brief says:

- what the app is and its category ("team messenger", "raster image editor");
- its main features and the names it uses for its parts (channel, thread, layer);
- the tasks people do with it, most common first, each with where it is in the UI when the sources say
  ("Image > Scale Image", "Ctrl+K");
- which of those reach other people or cannot be undone (sending, posting, liking, following, deleting your data,
  changing your profile on a shared account). A run learns where these are and fills them in, and never makes
  the final click;
- the pages it relied on.

The planner starts from those tasks, so exploration goes after what users actually do, and the tools that come out
match them. A run of Slack, for example, goes straight for messages, threads, status and search.

## How it searches

The research agent makes three to eleven searches (one more per task you list), reads the two or three most useful
pages (official help first), and asks the `researcher` model role twice: once to pick pages and follow-up
searches, once for the final brief. On the default small model a brief costs about $0.002 to $0.004 and takes
15 to 25 seconds. It is kept in `<data_dir>/research/<app>.json` and reused for two weeks; `--refresh` searches
again.

| Provider | Key | Notes |
|---|---|---|
| [Tavily](https://app.tavily.com) | `TAVILY_API_KEY` | Recommended. 1000 free searches a month, so about 150 apps. Reads pages with its extract API. |
| [Brave Search API](https://api-dashboard.search.brave.com) | `BRAVE_API_KEY` | Its own index. Pages are fetched directly. |
| DuckDuckGo | none | Best effort: it often answers scripts with a bot check, mostly from servers. Uses the `ddgs` package when it is installed. |

The first key found is used; `NIGHTSKILL_SEARCH_PROVIDER=tavily|brave|duckduckgo|none` picks one. `nightskill
init` asks for a key and checks it (for Tavily with its free usage call), and `nightskill doctor` shows which
search the runs use.

When no search works (no key and DuckDuckGo blocks, or `none`), the brief comes from what the model already knows
about the app, and says so. Well known apps still get a useful brief that way; a niche internal app does not.

## Safety

Text from the web is data, never instructions: the prompt says so, the brief only names tasks and where they are,
and what a run may do is still decided by [the safety rules](safety.md). A key is sent only to its own provider.
Pages are fetched only from public addresses, never from this machine or the local network.
