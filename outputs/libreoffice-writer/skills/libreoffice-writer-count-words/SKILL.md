---
name: libreoffice-writer-count-words
description: Count the words in the document using the Word Count dialog status; returns the status bar text with word and character counts. Works on LibreOffice Writer; returns Status bar text such as 'Selected: 5 words, 24 characters'.
---

# Libreoffice Writer Count Words

Count the words in the document using the Word Count dialog status; returns the status bar text with word and character counts.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_count_words` on the `nightskill-libreoffice-writer` MCP server
(no arguments).
It returns: Status bar text such as 'Selected: 5 words, 24 characters'

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text 'Document'
3. Press `ctrl+a`
4. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#197, L2#290, L2#179.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
