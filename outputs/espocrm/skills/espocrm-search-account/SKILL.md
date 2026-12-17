---
name: espocrm-search-account
description: Search the Accounts list by name and return the matching account rows (name, type, country). Works on EspoCRM; returns Rows of the Accounts list matching the search text.
---

# Espocrm Search Account

Search the Accounts list by name and return the matching account rows (name, type, country).

Learned automatically by nightskill from EspoCRM (run `espocrm-12171951-629d`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `espocrm_search_account` on the `nightskill-espocrm` MCP server
(`name`: Account name or part of it, e.g. Woodgrove).
It returns: Rows of the Accounts list matching the search text

## Steps (what the tool does in the app)

1. Click link 'Accounts'
2. Type `{name}` into textbox '' (replacing its content)
3. Click button 'Search'
4. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#1, L2#41, L2#7.
- Warning: DANGEROUS, not performed: Create Account starts a new record; not part of this read-only task
- Warning: DANGEROUS, not performed: Compose Email could send mail outside the sandbox if submitted
- Warning: DANGEROUS, not performed: Compose opens a mail composer that can send mail outside the sandbox
