---
name: bygfoot-swap-players
description: Swaps two players of our squad by their names, for example a first-eleven player with a substitute. Returns the squad rows after the swap; call bygfoot_read_squad to see the full squad first. Works on Bygfoot Football Manager; returns The squad rows after the swap, keyed by the column headers.
---

# Bygfoot Swap Players

Swaps two players of our squad by their names, for example a first-eleven player with a substitute. Returns the squad rows after the swap; call bygfoot_read_squad to see the full squad first.

Learned automatically by nightskill from Bygfoot Football Manager (run `bygfoot-12310509-0397`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `bygfoot_swap_players` on the `nightskill-bygfoot` MCP server
(`first_player`: name of the first player, as in the squad list, e.g. Kazimir Denness; `second_player`: name of the second player, as in the squad list).
It returns: The squad rows after the swap, keyed by the column headers.

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click page tab 'Player list 1'
3. Click table row '{first_player}'
4. Click table row '{second_player}'
5. Read the result (rows)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### bygfoot_swap_players -> bygfoot_rearrange_team

1. `bygfoot_swap_players` (Swaps two players of our squad by their names, for example a first-eleven player with a substitute): leaves the app ready for `bygfoot_rearrange_team`.
2. `bygfoot_rearrange_team` (Lets the game rearrange our team's players into its best lineup, changing the starting eleven and...): returns The rows of the Player list 1 table (Name, CPos, Pos, CSk, Sk, Fit, Status, Age, Etal) after the team was rearranged, as JSON records.

Example, with the arguments of the test that passed:

```
bygfoot_swap_players(first_player="Kazimir Denness", second_player="Ladislao Akam")
bygfoot_rearrange_team()  # shows "Kazimir Denness"
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#19, L2#946, L2#730.
- Warning: DANGEROUS, not performed: Quit (Ctrl-Q) ends the session and is forbidden by the user rule
