---
name: admin-panel-get-customer-details
description: Open a customer's change form from the Customers list and read their details (name, email, company, city, status, orders). Works on Acme CRM (Django admin); returns Visible text of the customer change form.
---

# Admin Panel Get Customer Details

Open a customer's change form from the Customers list and read their details (name, email, company, city, status, orders).

Learned automatically by nightskill from Acme CRM (Django admin) (run `admin-panel-12141901-b5e5`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `admin_panel_get_customer_details` on the `nightskill-admin-panel` MCP server
(`customer_name`: Exact customer name, e.g. Ada Lovelace).
It returns: Visible text of the customer change form

## Steps (what the tool does in the app)

1. Click link 'Customers'
2. Click link '{customer_name}'
3. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#850, L2#867, L2#851.
- Warning: DANGEROUS, not performed: LOG OUT ends the session
- Warning: DANGEROUS, not performed: bulk delete action combo; never delete customers
- Warning: DANGEROUS, not performed: Go applies the selected bulk action, which may delete customers
