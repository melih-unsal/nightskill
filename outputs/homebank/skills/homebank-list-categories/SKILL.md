---
name: homebank-list-categories
description: List the categories and subcategories of HomeBank by opening the Manage Categories screen. Returns the category names. Works on HomeBank; returns names of the categories and subcategories.
---

# Homebank List Categories

List the categories and subcategories of HomeBank by opening the Manage Categories screen. Returns the category names.

Learned automatically by nightskill from HomeBank (run `homebank-12142221-fa80`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `homebank_list_categories` on the `nightskill-homebank` MCP server
(no arguments).
It returns: names of the categories and subcategories

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click push button 'Category'
3. Read the result (items)
4. Press `Escape`

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#978, L2#979, L2#1074.
- Warning: DANGEROUS, not performed: Donate opens an external page outside the sandbox
- Warning: DANGEROUS, not performed: Save writes the sample file to disk; not needed for exploration
