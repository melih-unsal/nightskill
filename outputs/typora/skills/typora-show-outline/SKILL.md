---
name: typora-show-outline
description: Shows the outline sidebar of the open document, which lists its headings. Returns whether the outline is shown: checked or unchecked. Works on Typora; returns checked when the outline sidebar is shown, unchecked otherwise.
---

# Typora Show Outline

Shows the outline sidebar of the open document, which lists its headings. Returns whether the outline is shown: checked or unchecked.

Learned automatically by nightskill from Typora (run `typora-12310324-3594`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `typora_show_outline` on the `nightskill-typora` MCP server
(no arguments).
It returns: checked when the outline sidebar is shown, unchecked otherwise

## Steps (what the tool does in the app)

1. Click push button 'View'
2. Turn check menu item 'Outline Ctrl+Shift+1' on (click it unless it is on already)
3. Read the result (state of check menu item 'Outline Ctrl+Shift+1')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#21, L2#70, L2#82, L2#116.
- Warning: DANGEROUS, not performed: Buy License leads to a purchase and is forbidden by the user's rules
- Warning: DANGEROUS, not performed: Print sends the document to a printer outside the sandbox
