---
name: bygfoot-read-transfer-list
description: Opens the transfer list and returns every player on it with position, skill, age, team and league, so use it to see who is for sale before making an offer with bygfoot_make_transfer_offer. Works on Bygfoot Football Manager; returns The transfer list rows as JSON records: name, pos, sk, age, team and league of each listed player.
---

# Bygfoot Read Transfer List

Opens the transfer list and returns every player on it with position, skill, age, team and league, so use it to see who is for sale before making an offer with bygfoot_make_transfer_offer.

Learned automatically by nightskill from Bygfoot Football Manager (run `bygfoot-12310509-0397`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `bygfoot_read_transfer_list` on the `nightskill-bygfoot` MCP server
(no arguments).
It returns: The transfer list rows as JSON records: name, pos, sk, age, team and league of each listed player.

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click push button 'Show transferlist (T)'
3. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#13, L2#52, L2#139.
- Warning: DANGEROUS, not performed: Quit (Ctrl-Q) ends the session and is forbidden by the user rule
