---
name: bygfoot-offer-new-contract
description: Offers a new contract to one of our players, chosen by the row of the squad list that holds the player's name, such as '15 Luke Rainerio'. Returns the screen text after the offer, which names the player the offer was made for. Works on Bygfoot Football Manager; returns the visible text after the offer, which holds the name of the player the offer was made for.
---

# Bygfoot Offer New Contract

Offers a new contract to one of our players, chosen by the row of the squad list that holds the player's name, such as '15 Luke Rainerio'. Returns the screen text after the offer, which names the player the offer was made for.

Learned automatically by nightskill from Bygfoot Football Manager (run `bygfoot-12310509-0397`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `bygfoot_offer_new_contract` on the `nightskill-bygfoot` MCP server
(`player_row`: the squad list row of the player, number and name as shown, e.g. '15 Luke Rainerio').
It returns: the visible text after the offer, which holds the name of the player the offer was made for

## Steps (what the tool does in the app)

1. Click table row '{player_row}'
2. Click menu 'Player'
3. Click menu item 'Offer new contract'
4. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#21, L2#32, L2#45.
- Warning: DANGEROUS, not performed: Quit (Ctrl-Q) ends the session and is forbidden by the user rule
