---
name: homebank-read-balance-report
description: Open the Balance report and return its visible content. Works on HomeBank; returns Visible text of the Balance report, including 'Account filter'.
---

# Homebank Read Balance Report

Open the Balance report and return its visible content.

Learned automatically by nightskill from HomeBank (run `homebank-12142221-fa80`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `homebank_read_balance_report` on the `nightskill-homebank` MCP server
(no arguments).
It returns: Visible text of the Balance report, including 'Account filter'

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Reports'
3. Click menu item 'Balance...'
4. Wait 1.0 s
5. Read the result (texts)
6. Press `Escape`

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#1023.
- Warning: DANGEROUS, not performed: Donate opens an external page outside the sandbox
- Warning: DANGEROUS, not performed: Save writes the sample file to disk; not needed for exploration
