---
name: espocrm-list-account-cases
description: Open an account's detail view and return the cases listed in its Support tab. Works on EspoCRM; returns Case rows (name, number, status, priority) of the account.
---

# Espocrm List Account Cases

Open an account's detail view and return the cases listed in its Support tab.

Learned automatically by nightskill from EspoCRM (run `espocrm-12171951-629d`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `espocrm_list_account_cases` on the `nightskill-espocrm` MCP server
(`account_name`: Account name, e.g. Woodgrove Bank).
It returns: Case rows (name, number, status, priority) of the account

## Steps (what the tool does in the app)

1. Click link 'Accounts'
2. Click link '{account_name}'
3. Click button 'Support'
4. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#25, L2#4.
- Warning: DANGEROUS, not performed: Create Account starts a new record; not part of this read-only task
- Warning: DANGEROUS, not performed: Compose Email could send mail outside the sandbox if submitted
- Warning: DANGEROUS, not performed: Compose opens a mail composer that can send mail outside the sandbox
