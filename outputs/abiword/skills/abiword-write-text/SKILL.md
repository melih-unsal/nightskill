---
name: abiword-write-text
description: Write text into the document body and return the word count shown by the Word Count dialog as confirmation. Works on AbiWord; returns Word Count dialog text with the number of words.
---

# Abiword Write Text

Write text into the document body and return the word count shown by the Word Count dialog as confirmation.

Learned automatically by nightskill from AbiWord (run `abiword-12142221-24a1`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `abiword_write_text` on the `nightskill-abiword` MCP server
(`text`: Text to type into the document).
It returns: Word Count dialog text with the number of words

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text ''
3. Type `{text}` into text ''
4. Click menu 'Tools'
5. Click menu item 'Word Count...'
6. Read the result (texts)
7. Click push button 'Close'

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#1037, L2#973, L2#1034.
- Warning: DANGEROUS, not performed: OK would apply a revision mark to the document, changing it beyond the task
- Warning: DANGEROUS, not performed: New Revision starts revision tracking for the document, changing its state beyond the task
