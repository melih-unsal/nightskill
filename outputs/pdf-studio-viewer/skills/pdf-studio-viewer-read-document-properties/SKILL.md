---
name: pdf-studio-viewer-read-document-properties
description: Opens File > Properties for the open document, reads its General tab fields, and closes the dialog again. Works on PDF Studio Viewer; returns The General tab's labeled fields as one JSON record: File, Path, Number of Pages, Producer and the other fields shown there.
---

# Pdf Studio Viewer Read Document Properties

Opens File > Properties for the open document, reads its General tab fields, and closes the dialog again.

Learned automatically by nightskill from PDF Studio Viewer (run `pdf-studio-v-12310509-9140`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `pdf_studio_viewer_read_document_properties` on the `nightskill-pdf-studio-viewer` MCP server
(no arguments).
It returns: The General tab's labeled fields as one JSON record: File, Path, Number of Pages, Producer and the other fields shown there.

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click push button 'File'
3. Click label 'Properties'
4. Wait 1.0 s
5. Read the result (fields)
6. Click push button 'Close'

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#44, L2#56, L2#2, L2#19, L2#45, L2#57.
- Warning: DANGEROUS, not performed: Exit ends the session
- Warning: DANGEROUS, not performed: Send sends the document outside the sandbox
