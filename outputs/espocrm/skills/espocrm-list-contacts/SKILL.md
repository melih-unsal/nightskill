---
name: espocrm-list-contacts
description: Open the Contacts list and return its rows (name, account, email, phone). Works on EspoCRM; returns Contact rows as JSON records.
---

# Espocrm List Contacts

Open the Contacts list and return its rows (name, account, email, phone).

Learned automatically by nightskill from EspoCRM (run `espocrm-12171951-629d`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `espocrm_list_contacts` on the `nightskill-espocrm` MCP server
(no arguments).
It returns: Contact rows as JSON records

## Steps (what the tool does in the app)

1. Click link 'Contacts'
2. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#14.
- Warning: DANGEROUS, not performed: Create Account starts a new record; not part of this read-only task
- Warning: DANGEROUS, not performed: Compose Email could send mail outside the sandbox if submitted
- Warning: DANGEROUS, not performed: Compose opens a mail composer that can send mail outside the sandbox
