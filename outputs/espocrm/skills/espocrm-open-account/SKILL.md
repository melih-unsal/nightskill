---
name: espocrm-open-account
description: Open the detail view of an account from a search result list that is already showing, then return its fields. Use after espocrm_search_account has filtered the Accounts list by name. Works on EspoCRM; returns JSON record of the account detail fields (Name, Website, Email, Phone, addresses).
---

# Espocrm Open Account

Open the detail view of an account from a search result list that is already showing, then return its fields. Use after espocrm_search_account has filtered the Accounts list by name.

Learned automatically by nightskill from EspoCRM (run `espocrm-12171951-629d`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `espocrm_open_account` on the `nightskill-espocrm` MCP server
(`account_name`: Exact account name shown as link in the Accounts list, e.g. Woodgrove Bank).
It returns: JSON record of the account detail fields (Name, Website, Email, Phone, addresses)

## Steps (what the tool does in the app)

1. Click link '{account_name}'
2. Read the result (fields)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#1, L2#41, L2#3.
- Warning: DANGEROUS, not performed: Create Account starts a new record; not part of this read-only task
- Warning: DANGEROUS, not performed: Compose Email could send mail outside the sandbox if submitted
- Warning: DANGEROUS, not performed: Compose opens a mail composer that can send mail outside the sandbox
