---
name: libreoffice-writer-word-count
description: Count the words and characters of the Writer document via Tools > Word Count. Returns the text of the Word Count dialog (Document and Selection counts), then closes the dialog. Works on LibreOffice Writer; returns Text of the Word Count dialog with the word and character counts of the document.
---

# Libreoffice Writer Word Count

Count the words and characters of the Writer document via Tools > Word Count. Returns the text of the Word Count dialog (Document and Selection counts), then closes the dialog.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12141555-c0e9`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_word_count` on the `nightskill-libreoffice-writer` MCP server
(no arguments).
It returns: Text of the Word Count dialog with the word and character counts of the document

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Tools'
3. Click menu item 'Word Count...'
4. Read the result (texts)
5. Click push button 'Close'

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#614, L2#383, L2#581, L2#582, L2#625.
- Warning: DANGEROUS, not performed: Exit LibreOffice ends the session
- Warning: DANGEROUS, not performed: close-like control of the main window area; treat as unknown, do not press
- Warning: DANGEROUS, not performed: top-left push button may be a close or exit control for the window; avoid
