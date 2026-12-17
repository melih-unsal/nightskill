---
name: libreoffice-writer-copy-selection
description: Select all document text and copy it to the clipboard. Returns the status bar text with the selection count. Works on LibreOffice Writer; returns visible text including the Selected word count.
---

# Libreoffice Writer Copy Selection

Select all document text and copy it to the clipboard. Returns the status bar text with the selection count.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_copy_selection` on the `nightskill-libreoffice-writer` MCP server
(no arguments).
It returns: visible text including the Selected word count

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text 'Document'
3. Press `ctrl+a`
4. Click push button 'Copy'
5. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#197, L2#290, L2#283, L2#116, L2#25, L2#22.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
