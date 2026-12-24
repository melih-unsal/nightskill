---
name: audacity-export-wav
description: Exports the whole project audio as a WAV file into a chosen folder under a chosen file name, replacing any existing file with that name. Returns no output on screen; the Audacity window is shown again once the export is written. Works on Audacity; returns what the app shows after the last step.
---

# Audacity Export Wav

Exports the whole project audio as a WAV file into a chosen folder under a chosen file name, replacing any existing file with that name. Returns no output on screen; the Audacity window is shown again once the export is written.

An agent did this task once in Audacity, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `audacity_export_wav` on the `nightskill-audacity` MCP server
(`folder`: the folder to save the file in (for example /tmp); `file_name`: the name of the exported file (for example tone.wav)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click menu 'File': open the File menu to find Export Audio
2. Click menu item 'Export Audio...': open the Export Audio dialog
3. Type `{folder}` into text 'Folder' (replacing its content): set the folder to the target directory
4. Type `{file_name}` into text 'File Name' (replacing its content): enter the file name {file_name}
5. Click push button 'Export': start the export as WAV
6. Click push button 'Yes' if it shows: confirm replacing the existing file so the export completes
7. Read the result (rows)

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

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
