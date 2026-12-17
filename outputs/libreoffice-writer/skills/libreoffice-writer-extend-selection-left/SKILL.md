---
name: libreoffice-writer-extend-selection-left
description: Select the last character of the document text by pressing shift+Left at the end of the text; returns the status bar text with the selection count. Works on LibreOffice Writer; returns visible text including the status bar selection count.
---

# Libreoffice Writer Extend Selection Left

Select the last character of the document text by pressing shift+Left at the end of the text; returns the status bar text with the selection count.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_extend_selection_left` on the `nightskill-libreoffice-writer` MCP server
(no arguments).
It returns: visible text including the status bar selection count

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text 'Document'
3. Press `ctrl+End`
4. Press `shift+Left`
5. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#87, L2#22.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
