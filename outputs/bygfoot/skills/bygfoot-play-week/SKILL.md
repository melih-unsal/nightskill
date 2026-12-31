---
name: bygfoot-play-week
description: Plays the next week of the season by pressing Begin a new week and returns the visible texts after the week was played, including the Manager message about the result of our match. Works on Bygfoot Football Manager; returns The visible texts after the week was played, including the Manager message about the result of our match.
---

# Bygfoot Play Week

Plays the next week of the season by pressing Begin a new week and returns the visible texts after the week was played, including the Manager message about the result of our match.

Learned automatically by nightskill from Bygfoot Football Manager (run `bygfoot-12310509-0397`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `bygfoot_play_week` on the `nightskill-bygfoot` MCP server
(no arguments).
It returns: The visible texts after the week was played, including the Manager message about the result of our match.

## Steps (what the tool does in the app)

1. Click push button 'Begin a new week (Space)'
2. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#3, L2#15, L2#16, L2#27, L2#28, L2#2, L2#4, L2#39, L2#6, L2#1, L2#5, L2#7, L2#40.
- Warning: DANGEROUS, not performed: Quit (Ctrl-Q) ends the session and is forbidden by the user rule
