---
name: bygfoot-read-squad
description: Reads every player of our squad on the Player list 2 tab: number, name, position, skill, status, age, value, wage and contract. Works on Bygfoot Football Manager; returns The rows of the squad table (Name, Pos, Sk, Status, Age, Etal, Value, Wage, Contract) for all 17 players, as JSON records.
---

# Bygfoot Read Squad

Reads every player of our squad on the Player list 2 tab: number, name, position, skill, status, age, value, wage and contract.

Learned automatically by nightskill from Bygfoot Football Manager (run `bygfoot-12310509-0397`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `bygfoot_read_squad` on the `nightskill-bygfoot` MCP server
(no arguments).
It returns: The rows of the squad table (Name, Pos, Sk, Status, Age, Etal, Value, Wage, Contract) for all 17 players, as JSON records.

## Steps (what the tool does in the app)

1. Click menu 'Figures'
2. Click page tab 'Player list 2'
3. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#3, L2#6, L2#1, L2#2, L2#7, L2#19, L2#20, L2#21, L2#22, L2#23, L2#24, L2#25, L2#26, L2#27, L2#28, L2#29, L2#30, L2#31, L2#32, L2#33, L2#34, L2#35, L2#36, L2#37, L2#38, L2#39, L2#40, L2#41, L2#42, L2#43, L2#44, L2#45, L2#46, L2#47, L2#48, L2#49, L2#50, L2#51, L2#52, L2#53, L2#54, L2#55, L2#56, L2#57, L2#58, L2#59, L2#60, L2#117.
- Warning: DANGEROUS, not performed: Quit (Ctrl-Q) ends the session and is forbidden by the user rule
