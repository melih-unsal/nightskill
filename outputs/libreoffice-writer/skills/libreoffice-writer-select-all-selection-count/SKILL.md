---
name: libreoffice-writer-select-all-selection-count
description: Select all text in the Writer document body and return the status bar selection count (Selected: N words, M characters). Works on LibreOffice Writer; returns Visible text including the status bar 'Selected: N words, M characters'.
---

# Libreoffice Writer Select All Selection Count

Select all text in the Writer document body and return the status bar selection count (Selected: N words, M characters).

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12141555-c0e9`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_select_all_selection_count` on the `nightskill-libreoffice-writer` MCP server
(no arguments).
It returns: Visible text including the status bar 'Selected: N words, M characters'

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text 'Document'
3. Press `ctrl+a`
4. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#695, L2#639, L2#565, L2#633.
- Warning: DANGEROUS, not performed: Exit LibreOffice ends the session
- Warning: DANGEROUS, not performed: close-like control of the main window area; treat as unknown, do not press
- Warning: DANGEROUS, not performed: top-left push button may be a close or exit control for the window; avoid
