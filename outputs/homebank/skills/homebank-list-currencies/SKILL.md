---
name: homebank-list-currencies
description: List the currencies and exchange rates defined in HomeBank (Manage > Currencies). Returns the rows of the currencies table. Works on HomeBank; returns Currencies with symbols and rates.
---

# Homebank List Currencies

List the currencies and exchange rates defined in HomeBank (Manage > Currencies). Returns the rows of the currencies table.

Learned automatically by nightskill from HomeBank (run `homebank-12142221-fa80`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `homebank_list_currencies` on the `nightskill-homebank` MCP server
(no arguments).
It returns: Currencies with symbols and rates

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Manage'
3. Click menu item 'Currencies...'
4. Read the result (rows)
5. Press `Escape`

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#1067, L2#1048.
- Warning: DANGEROUS, not performed: Donate opens an external page outside the sandbox
- Warning: DANGEROUS, not performed: Save writes the sample file to disk; not needed for exploration
