---
name: texteditor-save-as
description: Use to save the current untitled Mousepad document under a file path via the Save As dialog. Returns the window title, which shows the saved file name. Works on Mousepad; returns The window title after saving, which contains the saved file name without an unsaved asterisk.
---

# Texteditor Save As

Use to save the current untitled Mousepad document under a file path via the Save As dialog. Returns the window title, which shows the saved file name.

Learned automatically by nightskill from Mousepad (run `texteditor-12111640-c44e`, 2026-12-11).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `texteditor_save_as` on the `nightskill-texteditor` MCP server
(`path`: File path such as ~/Documents/name.txt).
It returns: The window title after saving, which contains the saved file name without an unsaved asterisk.

## Steps (what the tool does in the app)

1. Press `ctrl+s`
2. Type `{path}` into text 'Name' (replacing its content)
3. Click push button 'Save'
4. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#111, L2#639, L2#633, L2#112.
- Warning: DANGEROUS, not performed: Cancel discards the save; only use it to leave without saving
- Warning: DANGEROUS, not performed: Yes restores previous session data, which may alter the editor state; not needed for the probe
- Warning: DANGEROUS, not performed: Quit closes the application
