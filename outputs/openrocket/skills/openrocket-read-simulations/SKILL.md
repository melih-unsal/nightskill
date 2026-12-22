---
name: openrocket-read-simulations
description: Reads the Flight simulations table: each simulation's name and motor with its results (apogee, max velocity, time to apogee, flight time, optimum delay) as records. Works on OpenRocket; returns JSON records of the simulation table rows.
---

# Openrocket Read Simulations

Reads the Flight simulations table: each simulation's name and motor with its results (apogee, max velocity, time to apogee, flight time, optimum delay) as records.

Learned automatically by nightskill from OpenRocket (run `openrocket-12212330-fa1c`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_read_simulations` on the `nightskill-openrocket` MCP server
(no arguments).
It returns: JSON records of the simulation table rows

## Steps (what the tool does in the app)

1. Click page tab 'Flight simulations'
2. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
