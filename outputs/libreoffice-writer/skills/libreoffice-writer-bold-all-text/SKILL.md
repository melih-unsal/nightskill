---
name: libreoffice-writer-bold-all-text
description: Make all text of the Writer document bold (select all, Ctrl+B) and return the document text. Use to bold the whole document. Works on LibreOffice Writer; returns Visible text of the window, including the status bar showing the selection count (e.g. 'Selected: 5 words, 23 characters') after bolding.
---

# Libreoffice Writer Bold All Text

Make all text of the Writer document bold (select all, Ctrl+B) and return the document text. Use to bold the whole document.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12141555-c0e9`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_bold_all_text` on the `nightskill-libreoffice-writer` MCP server
(no arguments).
It returns: Visible text of the window, including the status bar showing the selection count (e.g. 'Selected: 5 words, 23 characters') after bolding

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text 'Document'
3. Press `ctrl+a`
4. Press `ctrl+b`
5. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#695, L2#573, L2#565, L2#633.
- Warning: DANGEROUS, not performed: Exit LibreOffice ends the session
- Warning: DANGEROUS, not performed: close-like control of the main window area; treat as unknown, do not press
- Warning: DANGEROUS, not performed: top-left push button may be a close or exit control for the window; avoid
