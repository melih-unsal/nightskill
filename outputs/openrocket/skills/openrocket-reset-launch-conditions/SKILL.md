---
name: openrocket-reset-launch-conditions
description: Opens a new simulation dialog, resets launch conditions to default, then cancels. Returns the simulation rows. Works on OpenRocket; returns simulation rows.
---

# Openrocket Reset Launch Conditions

Opens a new simulation dialog, resets launch conditions to default, then cancels. Returns the simulation rows.

Learned automatically by nightskill from OpenRocket (run `openrocket-12212330-fa1c`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_reset_launch_conditions` on the `nightskill-openrocket` MCP server
(no arguments).
It returns: simulation rows

**Destructive:** clicks push button 'Reset to default'. The MCP server marks it with `destructiveHint`, so clients ask
before running it. Confirm with the user before you call it.

## Steps (what the tool does in the app)

1. Click page tab 'Flight simulations'
2. Click push button 'New simulation'
3. Click push button 'Reset to default'
4. Click push button 'Cancel'
5. Click push button 'Yes' if it shows
6. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#139.
