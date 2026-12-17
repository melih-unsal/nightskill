---
name: espocrm-open-contact
description: Open a contact's detail view from the Contacts list by name and return its fields (account, email, phone). Works on EspoCRM; returns Contact detail fields.
---

# Espocrm Open Contact

Open a contact's detail view from the Contacts list by name and return its fields (account, email, phone).

Learned automatically by nightskill from EspoCRM (run `espocrm-12171951-629d`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `espocrm_open_contact` on the `nightskill-espocrm` MCP server
(`contact_name`: Full name of the contact, e.g. Emma Novak).
It returns: Contact detail fields

## Steps (what the tool does in the app)

1. Click link 'Contacts'
2. Click link '{contact_name}'
3. Read the result (fields)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#64, L2#20.
- Warning: DANGEROUS, not performed: Create Account starts a new record; not part of this read-only task
- Warning: DANGEROUS, not performed: Compose Email could send mail outside the sandbox if submitted
- Warning: DANGEROUS, not performed: Compose opens a mail composer that can send mail outside the sandbox
