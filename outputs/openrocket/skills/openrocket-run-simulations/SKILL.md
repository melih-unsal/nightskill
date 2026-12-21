---
name: openrocket-run-simulations
description: Runs all flight simulations of the open design on the Flight simulations tab. Returns the simulation rows with name, configuration, apogee, max velocity, time to apogee, flight time and optimum delay. Works on OpenRocket; returns Text of the Flight simulations tab listing each simulation with its results.
---

# Openrocket Run Simulations

Runs all flight simulations of the open design on the Flight simulations tab. Returns the simulation rows with name, configuration, apogee, max velocity, time to apogee, flight time and optimum delay.

Learned automatically by nightskill from OpenRocket (run `openrocket-12211953-9002+openrocket-12211917-db03`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_run_simulations` on the `nightskill-openrocket` MCP server
(no arguments).
It returns: Text of the Flight simulations tab listing each simulation with its results.

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click page tab 'Flight simulations'
3. Click push button 'Run simulations'
4. Wait 5.0 s
5. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#55, L2#80, L2#121, L2#122, L2#128.
