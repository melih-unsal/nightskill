---
name: homebank-list-payees
description: List the payees known in HomeBank by opening the Manage Payees screen. Returns the payee names. Works on HomeBank; returns names of the payees.
---

# Homebank List Payees

List the payees known in HomeBank by opening the Manage Payees screen. Returns the payee names.

Learned automatically by nightskill from HomeBank (run `homebank-12142221-fa80`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `homebank_list_payees` on the `nightskill-homebank` MCP server
(no arguments).
It returns: names of the payees

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click push button 'Payee'
3. Read the result (items)
4. Press `Escape`

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#962, L2#963.
- Warning: DANGEROUS, not performed: Donate opens an external page outside the sandbox
- Warning: DANGEROUS, not performed: Save writes the sample file to disk; not needed for exploration
