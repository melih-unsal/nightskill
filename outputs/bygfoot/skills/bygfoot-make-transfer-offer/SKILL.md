---
name: bygfoot-make-transfer-offer
description: Makes a transfer offer for a player on the transfer list, with the given fee and wage, and presses OK. Returns the visible texts of the main window after the offer, including the Manager message the game shows after the offer. Works on Bygfoot Football Manager; returns The visible texts of the main window after the offer, including the Manager message: 'Your offer will be considered next week.' when the offer is sent.
---

# Bygfoot Make Transfer Offer

Makes a transfer offer for a player on the transfer list, with the given fee and wage, and presses OK. Returns the visible texts of the main window after the offer, including the Manager message the game shows after the offer.

Learned automatically by nightskill from Bygfoot Football Manager (run `bygfoot-12310509-0397`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `bygfoot_make_transfer_offer` on the `nightskill-bygfoot` MCP server
(`player`: Name of the player on the transfer list, for example Jody Fulford; `fee`: Transfer fee in the game's currency, for example 62000; `wage`: Weekly wage offered, for example 600).
It returns: The visible texts of the main window after the offer, including the Manager message: 'Your offer will be considered next week.' when the offer is sent.

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click push button 'Show transferlist (T)'
3. Click page tab 'Player list 2'
4. Click table row '{player}'
5. Type `{fee}` into spin button 'Fee'
6. Type `{wage}` into spin button 'Wage'
7. Click push button 'OK'
8. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#4, L2#5, L2#6, L2#3, L2#17, L2#31, L2#46, L2#52, L2#54, L2#55, L2#56, L2#57.
- Warning: DANGEROUS, not performed: Quit (Ctrl-Q) ends the session and is forbidden by the user rule
