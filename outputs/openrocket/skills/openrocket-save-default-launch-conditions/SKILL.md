---
name: openrocket-save-default-launch-conditions
description: Saves the launch conditions of a new simulation as the defaults for future simulations, then closes the dialog without adding it. Returns the simulation table rows. Works on OpenRocket; returns Simulation table rows after closing the dialog.
---

# Openrocket Save Default Launch Conditions

Saves the launch conditions of a new simulation as the defaults for future simulations, then closes the dialog without adding it. Returns the simulation table rows.

Learned automatically by nightskill from OpenRocket (run `openrocket-12212330-fa1c`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_save_default_launch_conditions` on the `nightskill-openrocket` MCP server
(no arguments).
It returns: Simulation table rows after closing the dialog

## Steps (what the tool does in the app)

1. Click page tab 'Flight simulations'
2. Click push button 'New simulation'
3. Click push button 'Save as default'
4. Click push button 'Cancel'
5. Click push button 'Yes' if it shows
6. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
