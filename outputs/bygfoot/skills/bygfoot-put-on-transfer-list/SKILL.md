---
name: bygfoot-put-on-transfer-list
description: Puts one of our players on the transfer list by name. Returns the squad rows after the change. Works on Bygfoot Football Manager; returns The squad rows after the change.
---

# Bygfoot Put On Transfer List

Puts one of our players on the transfer list by name. Returns the squad rows after the change.

Learned automatically by nightskill from Bygfoot Football Manager (run `bygfoot-12310509-0397`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `bygfoot_put_on_transfer_list` on the `nightskill-bygfoot` MCP server
(`player`: the squad row name, with its number, for example 8 Luke Rainerio).
It returns: The squad rows after the change.

## Steps (what the tool does in the app)

1. Click page tab 'Player list 2'
2. Click table row '{player}'
3. Click menu 'Player'
4. Click menu item 'Put on transfer list'
5. Read the result (rows)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### bygfoot_put_on_transfer_list -> bygfoot_remove_from_transfer_list

1. `bygfoot_put_on_transfer_list` (Puts one of our players on the transfer list by name): its `player` goes on to `bygfoot_remove_from_transfer_list` as `player`.
2. `bygfoot_remove_from_transfer_list` (Takes one of our players off the transfer list by name, so he is no longer for sale): returns The transfer list rows as JSON records after the player was removed from it.

Example, with the arguments of the test that passed:

```
bygfoot_put_on_transfer_list(player="Kazimir Denness")
bygfoot_remove_from_transfer_list(player="Kazimir Denness")  # shows "Jody Fulford"
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#20, L2#21, L2#32, L2#45.
- Warning: DANGEROUS, not performed: Quit (Ctrl-Q) ends the session and is forbidden by the user rule
