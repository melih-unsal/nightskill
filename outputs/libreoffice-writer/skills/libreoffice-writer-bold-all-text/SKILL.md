---
name: libreoffice-writer-bold-all-text
description: Select all document text, make it bold, and return the status bar text showing the selection. Works on LibreOffice Writer; returns visible text including 'Selected: N words, M characters'.
---

# Libreoffice Writer Bold All Text

Select all document text, make it bold, and return the status bar text showing the selection.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12141555-c0e9`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_bold_all_text` on the `nightskill-libreoffice-writer` MCP server
(no arguments).
It returns: visible text including 'Selected: N words, M characters'

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text 'Document'
3. Press `ctrl+a`
4. Press `ctrl+b`
5. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#573, L2#695.
- Warning: DANGEROUS, not performed: Exit LibreOffice ends the session
- Warning: DANGEROUS, not performed: close-like control of the main window area; treat as unknown, do not press
- Warning: DANGEROUS, not performed: top-left push button may be a close or exit control for the window; avoid
