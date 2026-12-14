---
name: admin-panel-add-customer
description: Add a new customer with name, email, company, city and status; returns the confirmation. Works on Acme CRM (Django admin); returns Page JSON containing the 'was added successfully' message.
---

# Admin Panel Add Customer

Add a new customer with name, email, company, city and status; returns the confirmation.

Learned automatically by nightskill from Acme CRM (Django admin) (run `admin-panel-12141901-b5e5`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `admin_panel_add_customer` on the `nightskill-admin-panel` MCP server
(`name`: Customer name; `email`: Customer email; `company`: Company; `city`: City; `status`: Lead, Active or Churned).
It returns: Page JSON containing the 'was added successfully' message

## Steps (what the tool does in the app)

1. Click link 'Customers'
2. Click link 'ADD CUSTOMER'
3. Type `{name}` into textbox 'Name:'
4. Type `{email}` into textbox 'Email:'
5. Type `{company}` into textbox 'Company:'
6. Type `{city}` into textbox 'City:'
7. Choose `{status}` in combobox 'Status:'
8. Click button '_save'
9. Read the result (page)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#884, L2#851, L2#843.
- Warning: DANGEROUS, not performed: LOG OUT ends the session
- Warning: DANGEROUS, not performed: bulk delete action combo; never delete customers
- Warning: DANGEROUS, not performed: Go applies the selected bulk action, which may delete customers
