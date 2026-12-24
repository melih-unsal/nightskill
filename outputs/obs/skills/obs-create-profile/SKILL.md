---
name: obs-create-profile
description: Creates a new OBS Studio profile with the given name from the Profile menu, without the auto-configuration wizard. Returns the app with the new profile active. Works on OBS Studio; returns what the app shows after the last step.
---

# Obs Create Profile

Creates a new OBS Studio profile with the given name from the Profile menu, without the auto-configuration wizard. Returns the app with the new profile active.

An agent did this task once in OBS Studio, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `obs_create_profile` on the `nightskill-obs` MCP server
(`profile_name`: name of the new profile (for example Podcast)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click menu item 'Profile': open the Profile menu to find New
2. Click menu item 'New': open the Add Profile dialog
3. Type `{profile_name}` into text (replacing its content): enter the profile name in the name field
4. Turn check box 'Show auto-configuration wizard' off (click it unless it is off already): untick the auto-configuration wizard so it does not start
5. Click push button 'OK': confirm the dialog to create the profile
6. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
