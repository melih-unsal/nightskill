---
name: openrocket-choose-motor
description: Puts a motor, found by its name, into a tube of the rocket for one motor configuration. Returns the table of the motor configurations. Works on OpenRocket; returns what the app shows after the last step.
---

# Openrocket Choose Motor

Puts a motor, found by its name, into a tube of the rocket for one motor configuration. Returns the table of the motor configurations.

An agent did this task once in OpenRocket, and nightskill made it a tool with `nightskill teach` (2026-12-31).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `openrocket_choose_motor` on the `nightskill-openrocket` MCP server
(`motor`: the motor name to search for in the motor list (for example J350W); `tube`: the tube that holds the motor, by its column in the table (for example Inner Tube); `configuration`: the motor configuration, as its row in Motors & Configuration names it (for example [B4-4])).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click page tab 'Rocket design': open its page
2. Click tree item '{tube}': open the {tube} to reach its motor settings
3. Click page tab 'Motors & Configuration': open the Motors & Configuration tab
4. Click table row '{configuration}, {tube}': select the {tube}'s motor row
5. Click push button 'Select motor': open the motor selection dialog
6. Type `{motor}` into text 'Search' (replacing its content): search for the motor by name
7. Click table row '{motor}': select the motor row in the list
8. Click push button 'OK': confirm the motor for the {tube}
9. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
