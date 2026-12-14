---
name: homebank-list-tags
description: List the tags defined in HomeBank (Manage > Tags). Returns the tag names. Works on HomeBank; returns Tag names.
---

# Homebank List Tags

List the tags defined in HomeBank (Manage > Tags). Returns the tag names.

Learned automatically by nightskill from HomeBank (run `homebank-12142221-fa80`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `homebank_list_tags` on the `nightskill-homebank` MCP server
(no arguments).
It returns: Tag names

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Manage'
3. Click menu item 'Tags...'
4. Read the result (items)
5. Press `Escape`

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#1075, L2#1077.
- Warning: DANGEROUS, not performed: Donate opens an external page outside the sandbox
- Warning: DANGEROUS, not performed: Save writes the sample file to disk; not needed for exploration
