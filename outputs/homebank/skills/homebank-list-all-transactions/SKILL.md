---
name: homebank-list-all-transactions
description: List transactions of all accounts via Transactions > Show all... Returns the rows of the transaction table. Works on HomeBank; returns JSON records of the transactions.
---

# Homebank List All Transactions

List transactions of all accounts via Transactions > Show all... Returns the rows of the transaction table.

Learned automatically by nightskill from HomeBank (run `homebank-12142221-fa80`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `homebank_list_all_transactions` on the `nightskill-homebank` MCP server
(no arguments).
It returns: JSON records of the transactions

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Transactions'
3. Click menu item 'Show all...'
4. Read the result (rows)
5. Press `Escape`

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#1019, L2#1009, L2#980.
- Warning: DANGEROUS, not performed: Donate opens an external page outside the sandbox
- Warning: DANGEROUS, not performed: Save writes the sample file to disk; not needed for exploration
