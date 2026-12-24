---
name: audacity-generate-white-noise
description: Generates white noise of a chosen amplitude as a new audio track using the Generate Noise dialog. Returns the audio track with the noise in it. Works on Audacity; returns what the app shows after the last step.
---

# Audacity Generate White Noise

Generates white noise of a chosen amplitude as a new audio track using the Generate Noise dialog. Returns the audio track with the noise in it.

An agent did this task once in Audacity, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `audacity_generate_white_noise` on the `nightskill-audacity` MCP server
(`amplitude`: the amplitude of the noise, between 0 and 1 (for example 0.3)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click menu 'Generate': open the Generate menu to find Noise
2. Click menu item 'Noise...': open the Noise dialog from the Generate menu
3. Type `{amplitude}` into text 'Amplitude (0-1)' (replacing its content): set amplitude to the wanted value in the Noise window
4. Click push button 'Generate': noise type is already White and amplitude is set; generate the noise now
5. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
