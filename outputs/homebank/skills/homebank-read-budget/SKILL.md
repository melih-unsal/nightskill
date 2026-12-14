---
name: homebank-read-budget
description: Read the monthly budget table per category (Manage > Budget (table view)). Returns the table rows. Works on HomeBank; returns Budget values per category and month.
---

# Homebank Read Budget

Read the monthly budget table per category (Manage > Budget (table view)). Returns the table rows.

Learned automatically by nightskill from HomeBank (run `homebank-12142221-fa80`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `homebank_read_budget` on the `nightskill-homebank` MCP server
(no arguments).
It returns: Budget values per category and month

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Manage'
3. Click menu item 'Budget (table view)...'
4. Read the result (rows)
5. Press `Escape`

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#1066, L2#1046.
- Warning: DANGEROUS, not performed: Donate opens an external page outside the sandbox
- Warning: DANGEROUS, not performed: Save writes the sample file to disk; not needed for exploration
