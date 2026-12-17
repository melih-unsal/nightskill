---
name: libreoffice-writer-make-text-bold
description: Make all text in the document bold. Returns the status bar text showing the selection size. Works on LibreOffice Writer; returns visible text including the selection count in the status bar.
---

# Libreoffice Writer Make Text Bold

Make all text in the document bold. Returns the status bar text showing the selection size.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_make_text_bold` on the `nightskill-libreoffice-writer` MCP server
(no arguments).
It returns: visible text including the selection count in the status bar

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text 'Document'
3. Press `ctrl+a`
4. Press `ctrl+b`
5. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#25, L2#197, L2#283.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
