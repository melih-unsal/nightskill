---
name: openrocket-run-simulations
description: Runs all flight simulations and returns the refreshed results table with each simulation's name, motor, apogee, velocity and times. Works on OpenRocket; returns JSON records of the simulation table rows after running.
---

# Openrocket Run Simulations

Runs all flight simulations and returns the refreshed results table with each simulation's name, motor, apogee, velocity and times.

Learned automatically by nightskill from OpenRocket (run `openrocket-12212330-fa1c`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_run_simulations` on the `nightskill-openrocket` MCP server
(no arguments).
It returns: JSON records of the simulation table rows after running

## Steps (what the tool does in the app)

1. Click page tab 'Flight simulations'
2. Click push button 'Run simulations'
3. Wait 5.0 s
4. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
