---
name: bygfoot-read-next-opponent
description: Reads our next opponent from the 'Your next opponent' panel of the squad screen, and returns that panel's text. Works on Bygfoot Football Manager; returns The visible text of the squad screen, including the 'Your next opponent' row with the opponent's name and league.
---

# Bygfoot Read Next Opponent

Reads our next opponent from the 'Your next opponent' panel of the squad screen, and returns that panel's text.

Learned automatically by nightskill from Bygfoot Football Manager (run `bygfoot-12310509-0397`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `bygfoot_read_next_opponent` on the `nightskill-bygfoot` MCP server
(no arguments).
It returns: The visible text of the squad screen, including the 'Your next opponent' row with the opponent's name and league.

## Steps (what the tool does in the app)

1. Click page tab 'Player list 1'
2. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#1.
- Warning: DANGEROUS, not performed: Quit (Ctrl-Q) ends the session and is forbidden by the user rule
