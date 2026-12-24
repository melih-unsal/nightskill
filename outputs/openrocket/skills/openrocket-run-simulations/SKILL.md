---
name: openrocket-run-simulations
description: Runs all flight simulations of the rocket design in OpenRocket and returns the table of results with velocity, apogee, deployment velocity, optimum delay, maximum velocity and acceleration for each simulation. Works on OpenRocket; returns what the app shows after the last step.
---

# Openrocket Run Simulations

Runs all flight simulations of the rocket design in OpenRocket and returns the table of results with velocity, apogee, deployment velocity, optimum delay, maximum velocity and acceleration for each simulation.

An agent did this task once in OpenRocket, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown).

## Fastest way: the MCP tool

Call `openrocket_run_simulations` on the `nightskill-openrocket` MCP server
(no arguments).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click page tab 'Flight simulations': open the Flight simulations tab
2. Click table row 'Simulation 1', or the first table row when there is none of that name: click the first simulation again so ctrl+a selects every simulation
3. Press `ctrl+a`: select every simulation in the table
4. Click push button 'Run simulations': run all selected simulations
5. Read the result (rows)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### openrocket_set_nose_cone -> openrocket_run_simulations

1. `openrocket_set_nose_cone` (Changes any settings of 'Nose cone' in one call: Nose cone shape, Length, Base diameter, Wall thi...): leaves the app ready for `openrocket_run_simulations`.
2. `openrocket_run_simulations` (Runs all flight simulations of the rocket design in OpenRocket and returns the table of results w...): returns what the app shows after the last step.

Example, with the arguments of the test that passed:

```
openrocket_set_nose_cone(length=20)
openrocket_run_simulations()
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
