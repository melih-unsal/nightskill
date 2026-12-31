---
name: openrocket-set-ignition-delay
description: Sets how many seconds a motor waits after its ignition event before it ignites (for an upper stage that event is the burnout of the stage below), for one motor configuration. Returns the table of the motor configurations. Works on OpenRocket; returns what the app shows after the last step.
---

# Openrocket Set Ignition Delay

Sets how many seconds a motor waits after its ignition event before it ignites (for an upper stage that event is the burnout of the stage below), for one motor configuration. Returns the table of the motor configurations.

An agent did this task once in OpenRocket, and nightskill made it a tool with `nightskill teach` (2026-12-31).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `openrocket_set_ignition_delay` on the `nightskill-openrocket` MCP server
(`delay_seconds`: seconds to wait after the ignition event (for example 5); `tube`: the tube that holds the motor, by its column in the table (for example Inner Tube); `configuration`: the motor configuration, as its row in Motors & Configuration names it (for example [B4-4])).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click page tab 'Rocket design': open its page
2. Click tree item '{tube}': select the motor mount to reach its motor settings
3. Click page tab 'Motors & Configuration': open the Motors & Configuration tab
4. Click table row '{configuration}, {tube}': select the motor row of the mount in the configuration table
5. Click push button 'Select ignition': open the ignition settings for the selected motor
6. Type `{delay_seconds}` into text 'plus' (replacing its content): set the delay after the previous stage's burnout to the wanted seconds
7. Click push button 'OK': confirm the ignition setting for this flight configuration
8. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
