---
name: admin-panel-read-customer
description: Open a customer's change page from the Customers list and return its fields (name, email, company, city, status). Works on Acme CRM (Django admin); returns JSON record of the customer's labeled fields.
---

# Admin Panel Read Customer

Open a customer's change page from the Customers list and return its fields (name, email, company, city, status).

Learned automatically by nightskill from Acme CRM (Django admin) (run `admin-panel-12141901-b5e5`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `admin_panel_read_customer` on the `nightskill-admin-panel` MCP server
(`customer_name`: Exact customer name as shown in the Customers list, e.g. Ada Lovelace).
It returns: JSON record of the customer's labeled fields

## Steps (what the tool does in the app)

1. Click link 'Customers'
2. Click link '{customer_name}'
3. Read the result (fields)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#850, L2#867, L2#851, L2#886.
- Warning: DANGEROUS, not performed: LOG OUT ends the session
- Warning: DANGEROUS, not performed: bulk delete action combo; never delete customers
- Warning: DANGEROUS, not performed: Go applies the selected bulk action, which may delete customers
