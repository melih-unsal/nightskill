---
name: audacity-normalize
description: Selects the whole audio track and normalizes its peak amplitude to a chosen dB level using the Normalize effect, then shows the track with the new level. Works on Audacity; returns what the app shows after the last step.
---

# Audacity Normalize

Selects the whole audio track and normalizes its peak amplitude to a chosen dB level using the Normalize effect, then shows the track with the new level.

An agent did this task once in Audacity, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `audacity_normalize` on the `nightskill-audacity` MCP server
(`peak_level`: peak amplitude target in dB (for example -6.0)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Press `ctrl+a`: select all audio so the effect applies to the whole track
2. Click menu 'Effect': open the Effect menu
3. Click menu 'Volume and Compression': open the Volume and Compression submenu
4. Click menu 'Volume and Compression': try to open the Normalize entry in the submenu
5. Click menu 'Volume and Compression': look again at the submenu to find Normalize
6. Click menu item 'Normalize...': open the Normalize dialog
7. Type `{peak_level}` into text (replacing its content): set the peak normalize target in dB
8. Click push button 'Apply': apply the normalize effect and close the dialog
9. Read the result (rows)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### audacity_generate_sine_tone -> audacity_normalize

1. `audacity_generate_sine_tone` (Generates a sine tone of a chosen frequency on a new track using the Tone generator, with the def...): leaves the app ready for `audacity_normalize`.
2. `audacity_normalize` (Selects the whole audio track and normalizes its peak amplitude to a chosen dB level using the No...): returns what the app shows after the last step.

Example, with the arguments of the test that passed:

```
audacity_generate_sine_tone(frequency="300")
audacity_normalize(peak_level="-6.0")
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
