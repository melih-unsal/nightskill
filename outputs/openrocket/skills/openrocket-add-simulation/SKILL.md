---
name: openrocket-add-simulation
description: Adds a new flight simulation with the given average windspeed and launch altitude, runs it, and returns the simulations table. Works on OpenRocket; returns Rows of the simulations table including the new simulation.
---

# Openrocket Add Simulation

Adds a new flight simulation with the given average windspeed and launch altitude, runs it, and returns the simulations table.

Learned automatically by nightskill from OpenRocket (run `openrocket-12212330-fa1c`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_add_simulation` on the `nightskill-openrocket` MCP server
(`windspeed`: Average windspeed in m/s, e.g. 3; `altitude`: Launch altitude in m, e.g. 100).
It returns: Rows of the simulations table including the new simulation.

## Steps (what the tool does in the app)

1. Click page tab 'Flight simulations'
2. Click push button 'New simulation'
3. Type `{windspeed}` into text 'Average windspeed' (replacing its content)
4. Type `{altitude}` into text 'Altitude' (replacing its content)
5. Click push button 'OK'
6. Wait 5.0 s
7. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
