---
name: texteditor-save-as
description: Save the current document under a file path via File > Save As. Returns the window title showing the saved path. Works on Mousepad; returns The window title containing the saved file path.
---

# Texteditor Save As

Save the current document under a file path via File > Save As. Returns the window title showing the saved path.

Learned automatically by nightskill from Mousepad (run `texteditor-12141635-782a`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `texteditor_save_as` on the `nightskill-texteditor` MCP server
(`file_path`: Path to save to, e.g. ~/Documents/test_note.txt).
It returns: The window title containing the saved file path

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'File'
3. Click menu item 'Save As...'
4. Type `{file_path}` into text 'Name' (replacing its content)
5. Click push button 'Save'
6. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#767, L2#753.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Close Window ends the editing session
