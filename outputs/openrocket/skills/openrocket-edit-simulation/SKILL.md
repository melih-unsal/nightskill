---
name: openrocket-edit-simulation
description: Edits a simulation's name and wind and altitude conditions, then returns the simulation rows. Works on OpenRocket; returns simulation table rows.
---

# Openrocket Edit Simulation

Edits a simulation's name and wind and altitude conditions, then returns the simulation rows.

Learned automatically by nightskill from OpenRocket (run `openrocket-12212330-fa1c`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_edit_simulation` on the `nightskill-openrocket` MCP server
(`simulation`: Current row name e.g. 'Simulation 2 [B4-4]'; `name`: New name; `average_windspeed`: Average windspeed; `altitude`: Launch altitude).
It returns: simulation table rows

## Steps (what the tool does in the app)

1. Click page tab 'Flight simulations'
2. Click table row '{simulation}'
3. Click push button 'Edit simulation'
4. Type `{name}` into text 'Name' (replacing its content)
5. Click page tab 'Launch conditions'
6. Type `{average_windspeed}` into text 'Average windspeed' (replacing its content)
7. Type `{altitude}` into text 'Altitude' (replacing its content)
8. Click push button 'OK'
9. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
