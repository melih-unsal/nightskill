---
name: admin-panel-read-customer-details
description: Open a customer's change form and return its details (name, email, company, city, status). Works on Acme CRM (Django admin); returns visible text of the customer change form.
---

# Admin Panel Read Customer Details

Open a customer's change form and return its details (name, email, company, city, status).

Learned automatically by nightskill from Acme CRM (Django admin) (run `admin-panel-12141555-7ab4`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `admin_panel_read_customer_details` on the `nightskill-admin-panel` MCP server
(`customer_name`: Exact customer name as in the list).
It returns: visible text of the customer change form

## Steps (what the tool does in the app)

1. Click link 'Customers'
2. Click link '{customer_name}'
3. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#471, L2#465.
- Warning: DANGEROUS, not performed: LOG OUT ends the session
- Warning: DANGEROUS, not performed: The bulk action combobox offers Delete selected customers; never choose it.
- Warning: DANGEROUS, not performed: Change my password would modify the account password
