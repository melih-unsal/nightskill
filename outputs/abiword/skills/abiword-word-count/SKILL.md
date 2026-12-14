---
name: abiword-word-count
description: Count the words in the current document using Tools > Word Count. Returns the dialog text with the statistics, then closes the dialog. Works on AbiWord; returns Word Count dialog statistics (words, paragraphs, characters, lines, pages).
---

# Abiword Word Count

Count the words in the current document using Tools > Word Count. Returns the dialog text with the statistics, then closes the dialog.

Learned automatically by nightskill from AbiWord (run `abiword-12142221-24a1`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `abiword_word_count` on the `nightskill-abiword` MCP server
(no arguments).
It returns: Word Count dialog statistics (words, paragraphs, characters, lines, pages)

## Steps (what the tool does in the app)

1. Click menu 'Tools'
2. Click menu item 'Word Count...'
3. Read the result (texts)
4. Click push button 'Close'

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#973, L2#1038, L2#1006, L2#1034.
- Warning: DANGEROUS, not performed: OK would apply a revision mark to the document, changing it beyond the task
- Warning: DANGEROUS, not performed: New Revision starts revision tracking for the document, changing its state beyond the task
