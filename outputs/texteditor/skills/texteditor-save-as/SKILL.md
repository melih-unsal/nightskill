---
name: texteditor-save-as
description: Use to save the current untitled Mousepad document to a file path via the Save As dialog. Returns the window title after saving. Works on Mousepad; returns The window title after the save, normally the saved file path followed by ' - Mousepad'.
---

# Texteditor Save As

Use to save the current untitled Mousepad document to a file path via the Save As dialog. Returns the window title after saving.

Learned automatically by nightskill from Mousepad (run `texteditor-12101351-3b1b`, 2026-12-10).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `texteditor_save_as` on the `nightskill-texteditor` MCP server
(`file_path`: Full file path such as ~/Documents/name.txt).
It returns: The window title after the save, normally the saved file path followed by ' - Mousepad'.

## Steps (what the tool does in the app)

1. Press `ctrl+s`
2. Type `{file_path}` into text 'Name' (replacing its content)
3. Click push button 'Save'
4. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#111, L2#119, L2#112, L2#519.
- Warning: DANGEROUS, not performed: Cancel discards the save; only use it to leave without saving
- Warning: click menu 'Edit' -> opened screen 'Untitled 1 - Mousepad'; no visible change
- Warning: DANGEROUS, not performed: Delete Selection removes text
