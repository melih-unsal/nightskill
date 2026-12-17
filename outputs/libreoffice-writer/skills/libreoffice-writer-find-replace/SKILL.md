---
name: libreoffice-writer-find-replace
description: Replace every occurrence of a word or phrase in the Writer document with another text using Find and Replace. Returns the resulting document text. Works on LibreOffice Writer; returns the document text after replacement.
---

# Libreoffice Writer Find Replace

Replace every occurrence of a word or phrase in the Writer document with another text using Find and Replace. Returns the resulting document text.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_find_replace` on the `nightskill-libreoffice-writer` MCP server
(`find`: text to search for; `replace`: replacement text).
It returns: the document text after replacement

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text 'Document'
3. Press `ctrl+h`
4. Click text 'Find'
5. Press `ctrl+a`
6. Type `{find}` into text 'Find'
7. Click text 'Replace'
8. Press `ctrl+a`
9. Type `{replace}` into text 'Replace'
10. Click push button 'Replace All'
11. Press `Escape`
12. Read the result (element of text 'Document')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#333, L2#355, L2#37, L2#102.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
