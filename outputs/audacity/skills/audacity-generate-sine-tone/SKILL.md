---
name: audacity-generate-sine-tone
description: Generates a sine tone of a chosen frequency on a new track using the Tone generator, with the default duration and amplitude kept. Returns the generated audio track. Works on Audacity; returns what the app shows after the last step.
---

# Audacity Generate Sine Tone

Generates a sine tone of a chosen frequency on a new track using the Tone generator, with the default duration and amplitude kept. Returns the generated audio track.

An agent did this task once in Audacity, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `audacity_generate_sine_tone` on the `nightskill-audacity` MCP server
(`frequency`: frequency of the tone in Hz (for example 300)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click menu 'Generate': open the Generate menu to find the Tone generator
2. Click menu item 'Tone...': open the Tone dialog to set the frequency
3. Type `{frequency}` into text 'Frequency (Hz)' (replacing its content): set the frequency field to the wanted Hz value
4. Click push button 'Generate': generate the sine tone with the Generate button and close the dialog
5. Read the result (rows)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### audacity_generate_sine_tone -> audacity_export_wav

1. `audacity_generate_sine_tone` (Generates a sine tone of a chosen frequency on a new track using the Tone generator, with the def...): leaves the app ready for `audacity_export_wav`.
2. `audacity_export_wav` (Exports the whole project audio as a WAV file into a chosen folder under a chosen file name, repl...): returns what the app shows after the last step.

Example, with the arguments of the test that passed:

```
audacity_generate_sine_tone(frequency="300")
audacity_export_wav(folder="/tmp", file_name="tone.wav")
```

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
