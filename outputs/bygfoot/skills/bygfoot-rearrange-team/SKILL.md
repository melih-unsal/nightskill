---
name: bygfoot-rearrange-team
description: Uses the Rearrange team menu command of the game to rearrange our team's players, which changes the starting eleven and the substitutes. Returns the squad rows after the rearrangement, so read them to see who now starts. Works on Bygfoot Football Manager; returns The rows of the Player list 1 table (Name, CPos, Pos, CSk, Sk, Fit, Status, Age, Etal) after the rearrangement, as JSON records.
---

# Bygfoot Rearrange Team

Uses the Rearrange team menu command of the game to rearrange our team's players, which changes the starting eleven and the substitutes. Returns the squad rows after the rearrangement, so read them to see who now starts.

Learned automatically by nightskill from Bygfoot Football Manager (run `bygfoot-12310509-0397`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `bygfoot_rearrange_team` on the `nightskill-bygfoot` MCP server
(no arguments).
It returns: The rows of the Player list 1 table (Name, CPos, Pos, CSk, Sk, Fit, Status, Age, Etal) after the rearrangement, as JSON records.

## Steps (what the tool does in the app)

1. Press `alt+t`
2. Click menu item 'Rearrange team'
3. Read the result (rows)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### bygfoot_swap_players -> bygfoot_rearrange_team

1. `bygfoot_swap_players` (Swaps two players of our squad by their names, for example a first-eleven player with a substitute): leaves the app ready for `bygfoot_rearrange_team`.
2. `bygfoot_rearrange_team` (Uses the Rearrange team menu command of the game to rearrange our team's players, which changes...): returns The rows of the Player list 1 table (Name, CPos, Pos, CSk, Sk, Fit, Status, Age, Etal) after the rearrangement, as JSON records.

Example, with the arguments of the test that passed:

```
bygfoot_swap_players(first_player="Kazimir Denness", second_player="Ladislao Akam")
bygfoot_rearrange_team()  # shows "Kazimir Denness"
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit (Ctrl-Q) ends the session and is forbidden by the user rule
