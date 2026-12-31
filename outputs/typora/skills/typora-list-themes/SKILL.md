---
name: typora-list-themes
description: Opens the Themes menu and lists the names of the installed Typora themes. Returns the theme names as text; pass one of them as theme to typora_switch_theme. Works on Typora; returns The visible text of the open Themes menu: the names of the installed themes, such as Github, Newsprint, Night, Pixyll and Whitey.
---

# Typora List Themes

Opens the Themes menu and lists the names of the installed Typora themes. Returns the theme names as text; pass one of them as theme to typora_switch_theme.

Learned automatically by nightskill from Typora (run `typora-12310324-3594`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `typora_list_themes` on the `nightskill-typora` MCP server
(no arguments).
It returns: The visible text of the open Themes menu: the names of the installed themes, such as Github, Newsprint, Night, Pixyll and Whitey.

## Steps (what the tool does in the app)

1. Click push button 'Themes'
2. Read the result (texts)
3. Press `Escape`

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#22, L2#17, L2#78, L2#56.
- Warning: DANGEROUS, not performed: Buy License leads to a purchase and is forbidden by the user's rules
- Warning: DANGEROUS, not performed: Print sends the document to a printer outside the sandbox
