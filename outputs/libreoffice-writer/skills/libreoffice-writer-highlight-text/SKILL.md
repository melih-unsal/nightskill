---
name: libreoffice-writer-highlight-text
description: Highlight all text in the Writer document with the current highlighting color. Returns the status bar text showing the selection size. Works on LibreOffice Writer; returns Visible text including the status bar selection count.
---

# Libreoffice Writer Highlight Text

Highlight all text in the Writer document with the current highlighting color. Returns the status bar text showing the selection size.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_highlight_text` on the `nightskill-libreoffice-writer` MCP server
(no arguments).
It returns: Visible text including the status bar selection count

## Steps (what the tool does in the app)

1. Click text 'Document'
2. Press `ctrl+a`
3. Click push button 'Character Highlighting Color'
4. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
