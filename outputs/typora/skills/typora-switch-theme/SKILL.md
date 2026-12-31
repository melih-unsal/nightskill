---
name: typora-switch-theme
description: Switches Typora to the named theme. Call typora_list_themes first when the exact theme name is not known. Returns 'checked' when the theme is now the ticked one in the Themes menu. Works on Typora; returns 'checked' when the theme is now the ticked one, 'unchecked' otherwise.
---

# Typora Switch Theme

Switches Typora to the named theme. Call typora_list_themes first when the exact theme name is not known. Returns 'checked' when the theme is now the ticked one in the Themes menu.

Learned automatically by nightskill from Typora (run `typora-12310324-3594`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `typora_switch_theme` on the `nightskill-typora` MCP server
(`theme`: the exact theme name).
It returns: 'checked' when the theme is now the ticked one, 'unchecked' otherwise

## Steps (what the tool does in the app)

1. Press `alt+t`
2. Wait 1.0 s
3. Click check menu item '{theme}'
4. Read the result (state of check menu item '{theme}')
5. Press `Escape`

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#22, L2#23, L2#24, L2#56, L2#17.
- Warning: DANGEROUS, not performed: Buy License leads to a purchase and is forbidden by the user's rules
- Warning: DANGEROUS, not performed: Print sends the document to a printer outside the sandbox
