---
name: pdf-studio-viewer-rotate-right
description: Rotates the view of the open page clockwise, one click per call. Returns the zoom value now shown in the Zoom To field. Works on PDF Studio Viewer; returns The zoom value shown in the Zoom To field after the rotate click.
---

# Pdf Studio Viewer Rotate Right

Rotates the view of the open page clockwise, one click per call. Returns the zoom value now shown in the Zoom To field.

Learned automatically by nightskill from PDF Studio Viewer (run `pdf-studio-v-12310509-9140`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `pdf_studio_viewer_rotate_right` on the `nightskill-pdf-studio-viewer` MCP server
(no arguments).
It returns: The zoom value shown in the Zoom To field after the rotate click.

## Steps (what the tool does in the app)

1. Click push button 'Right'
2. Read the result (element of text 'Zoom To')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Exit ends the session
- Warning: DANGEROUS, not performed: Send sends the document outside the sandbox
