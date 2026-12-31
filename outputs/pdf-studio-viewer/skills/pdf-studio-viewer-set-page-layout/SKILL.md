---
name: pdf-studio-viewer-set-page-layout
description: Sets the page layout of the open PDF (Single, Single Continuous, Facing, Facing Continuous, Cover, Cover Continuous) through the Layout menu. Returns 'checked' when the chosen layout is the one now set in the menu. Works on PDF Studio Viewer; returns 'checked' when the chosen layout is set in the Layout menu, 'unchecked' otherwise.
---

# Pdf Studio Viewer Set Page Layout

Sets the page layout of the open PDF (Single, Single Continuous, Facing, Facing Continuous, Cover, Cover Continuous) through the Layout menu. Returns 'checked' when the chosen layout is the one now set in the menu.

Learned automatically by nightskill from PDF Studio Viewer (run `pdf-studio-v-12310509-9140`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `pdf_studio_viewer_set_page_layout` on the `nightskill-pdf-studio-viewer` MCP server
(`layout`: the page layout to set, copied exactly from the Layout menu).
It returns: 'checked' when the chosen layout is set in the Layout menu, 'unchecked' otherwise.

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click push button 'Layout'
3. Click menu item '{layout}'
4. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#8, L2#10, L2#27, L2#33, L2#47.
- Warning: DANGEROUS, not performed: Exit ends the session
- Warning: DANGEROUS, not performed: Send sends the document outside the sandbox
