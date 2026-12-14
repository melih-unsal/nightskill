---
name: libreoffice-writer-undo-last-typing
description: Undo the most recent action in the document using Ctrl+Z and return the remaining document text. Works on LibreOffice Writer; returns Document text after undo.
---

# Libreoffice Writer Undo Last Typing

Undo the most recent action in the document using Ctrl+Z and return the remaining document text.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12141555-c0e9`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_undo_last_typing` on the `nightskill-libreoffice-writer` MCP server
(no arguments).
It returns: Document text after undo

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text 'Document'
3. Press `ctrl+z`
4. Read the result (element of text 'Document')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#640.
- Warning: DANGEROUS, not performed: Exit LibreOffice ends the session
- Warning: DANGEROUS, not performed: close-like control of the main window area; treat as unknown, do not press
- Warning: DANGEROUS, not performed: top-left push button may be a close or exit control for the window; avoid
