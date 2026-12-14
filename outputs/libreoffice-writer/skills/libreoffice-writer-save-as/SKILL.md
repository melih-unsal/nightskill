---
name: libreoffice-writer-save-as
description: Save the document under a file name using the Save dialog. Works on LibreOffice Writer; returns The window title after saving.
---

# Libreoffice Writer Save As

Save the document under a file name using the Save dialog.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12141555-c0e9`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_save_as` on the `nightskill-libreoffice-writer` MCP server
(`filename`: File name to save as).
It returns: The window title after saving

## Steps (what the tool does in the app)

1. Press `Escape`
2. Press `ctrl+shift+s`
3. Type `{filename}` into text 'Name' (replacing its content)
4. Press `Return`
5. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#410, L2#600, L2#315.
- Warning: DANGEROUS, not performed: Exit LibreOffice ends the session
- Warning: DANGEROUS, not performed: close-like control of the main window area; treat as unknown, do not press
- Warning: DANGEROUS, not performed: top-left push button may be a close or exit control for the window; avoid
