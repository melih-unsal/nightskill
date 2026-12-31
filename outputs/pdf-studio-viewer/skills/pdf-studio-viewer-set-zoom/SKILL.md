---
name: pdf-studio-viewer-set-zoom
description: Sets the zoom of the open document to a given percentage. Returns the zoom value now shown in the Zoom To field. Works on PDF Studio Viewer; returns The zoom percentage shown in the Zoom To field, e.g. 150%.
---

# Pdf Studio Viewer Set Zoom

Sets the zoom of the open document to a given percentage. Returns the zoom value now shown in the Zoom To field.

Learned automatically by nightskill from PDF Studio Viewer (run `pdf-studio-v-12310509-9140`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `pdf_studio_viewer_set_zoom` on the `nightskill-pdf-studio-viewer` MCP server
(`zoom`: zoom percentage without the % sign, for example 150).
It returns: The zoom percentage shown in the Zoom To field, e.g. 150%.

## Steps (what the tool does in the app)

1. Type `{zoom}` into text 'Zoom To' (replacing its content)
2. Press `Return`
3. Read the result (element of text 'Zoom To')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#5, L2#9, L2#31, L2#37.
- Warning: DANGEROUS, not performed: Exit ends the session
- Warning: DANGEROUS, not performed: Send sends the document outside the sandbox
