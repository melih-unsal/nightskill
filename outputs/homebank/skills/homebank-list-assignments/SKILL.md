---
name: homebank-list-assignments
description: List the keyword-to-payee assignment rules (Manage > Assignments). Returns the rules table rows. Works on HomeBank; returns Assignment rules (keyword, payee, category).
---

# Homebank List Assignments

List the keyword-to-payee assignment rules (Manage > Assignments). Returns the rules table rows.

Learned automatically by nightskill from HomeBank (run `homebank-12142221-fa80`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `homebank_list_assignments` on the `nightskill-homebank` MCP server
(no arguments).
It returns: Assignment rules (keyword, payee, category)

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Manage'
3. Click menu item 'Assignments...'
4. Read the result (rows)
5. Press `Escape`

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#1044.
- Warning: DANGEROUS, not performed: Donate opens an external page outside the sandbox
- Warning: DANGEROUS, not performed: Save writes the sample file to disk; not needed for exploration
