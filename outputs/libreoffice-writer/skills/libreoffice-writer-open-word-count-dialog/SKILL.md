---
name: libreoffice-writer-open-word-count-dialog
description: Open Tools > Word Count and read the dialog's figures for words and characters, then close it. Returns the visible dialog text. Works on LibreOffice Writer; returns Word Count dialog figures.
---

# Libreoffice Writer Open Word Count Dialog

Open Tools > Word Count and read the dialog's figures for words and characters, then close it. Returns the visible dialog text.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_open_word_count_dialog` on the `nightskill-libreoffice-writer` MCP server
(no arguments).
It returns: Word Count dialog figures

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Tools'
3. Click menu item 'Word Count...'
4. Read the result (texts)
5. Click push button 'Close'

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#41, L2#190, L2#180.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
