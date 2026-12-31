---
name: openrocket-find-motors
description: Searches the motor list for a text and shows the motors that match, with their size, without choosing one. The list is that of one tube in one motor configuration. Works on OpenRocket; returns what the app shows after the last step.
---

# Openrocket Find Motors

Searches the motor list for a text and shows the motors that match, with their size, without choosing one. The list is that of one tube in one motor configuration.

An agent did this task once in OpenRocket, and nightskill made it a tool with `nightskill teach` (2026-12-31).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `openrocket_find_motors` on the `nightskill-openrocket` MCP server
(`search_text`: text to find in the motor name (for example O8000); `tube`: the tube that holds the motor, by its column in the table (for example Inner Tube); `configuration`: the motor configuration, as its row in Motors & Configuration names it (for example [B4-4])).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click page tab 'Rocket design': open its page
2. Click tree item '{tube}': select the tube so its motor list can be opened
3. Click page tab 'Motors & Configuration': open the Motors & Configuration tab that shows the motor list
4. Click table row '{configuration}, {tube}': select the row of the configuration, in the column of the tube
5. Click push button 'Select motor': open the motor selection dialog for the tube
6. Type `{search_text}` into text 'Search' (replacing its content): type the search text into the Search field to filter the motors
7. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
