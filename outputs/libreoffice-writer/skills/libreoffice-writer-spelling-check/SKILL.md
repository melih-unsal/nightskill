---
name: libreoffice-writer-spelling-check
description: Open the Spelling dialog for the document text, read what it shows, then close it. Returns the visible text. Works on LibreOffice Writer; returns visible dialog text.
---

# Libreoffice Writer Spelling Check

Open the Spelling dialog for the document text, read what it shows, then close it. Returns the visible text.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_spelling_check` on the `nightskill-libreoffice-writer` MCP server
(no arguments).
It returns: visible dialog text

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click push button 'Spelling'
3. Read the result (texts)
4. Press `Escape`

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#151, L2#129.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
