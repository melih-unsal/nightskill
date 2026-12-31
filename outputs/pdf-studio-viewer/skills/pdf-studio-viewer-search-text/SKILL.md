---
name: pdf-studio-viewer-search-text
description: Finds a word or phrase in the open PDF using Advanced Search and returns the number of occurrences found. Returns the occurrence count text, such as '1 Text Occurrence'. Works on PDF Studio Viewer; returns The visible text of the Search dialog, including the '<n> Text Occurrences' line that gives the number of matches.
---

# Pdf Studio Viewer Search Text

Finds a word or phrase in the open PDF using Advanced Search and returns the number of occurrences found. Returns the occurrence count text, such as '1 Text Occurrence'.

Learned automatically by nightskill from PDF Studio Viewer (run `pdf-studio-v-12310509-9140`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `pdf_studio_viewer_search_text` on the `nightskill-pdf-studio-viewer` MCP server
(`term`: The word or phrase to find in the open document, for example Total).
It returns: The visible text of the Search dialog, including the '<n> Text Occurrences' line that gives the number of matches.

## Steps (what the tool does in the app)

1. Click push button 'Advanced Search'
2. Type `{term}` into text 'Word or phrase' (replacing its content)
3. Click push button 'Search'
4. Wait 1.0 s
5. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#21, L2#25, L2#66, L2#71, L2#80, L2#81, L2#63.
- Warning: DANGEROUS, not performed: Exit ends the session
- Warning: DANGEROUS, not performed: Send sends the document outside the sandbox
