---
name: bygfoot-remove-from-transfer-list
description: Takes one of our players off the transfer list by name, so he is no longer for sale. Returns the transfer list after the change; call bygfoot_read_transfer_list to see the list again. Works on Bygfoot Football Manager; returns The transfer list rows as JSON records after the player was removed from it.
---

# Bygfoot Remove From Transfer List

Takes one of our players off the transfer list by name, so he is no longer for sale. Returns the transfer list after the change; call bygfoot_read_transfer_list to see the list again.

Learned automatically by nightskill from Bygfoot Football Manager (run `bygfoot-12310509-0397`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `bygfoot_remove_from_transfer_list` on the `nightskill-bygfoot` MCP server
(`player`: name of one of our players who is on the transfer list, as in the squad, for example Kazimir Denness).
It returns: The transfer list rows as JSON records after the player was removed from it.

**Destructive:** clicks menu item 'Remove from transfer list'. The MCP server marks it with `destructiveHint`, so clients may
ask before running it. Call it when the user asked for it.

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click page tab 'Player list 2'
3. Click table row '{player}'
4. Click menu 'Player'
5. Click menu item 'Remove from transfer list'
6. Click push button 'Show transferlist (T)'
7. Read the result (rows)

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
- Evidence: memory items L2#13, L2#21, L2#32, L2#45, L2#52.
- Warning: DANGEROUS, not performed: Quit (Ctrl-Q) ends the session and is forbidden by the user rule
