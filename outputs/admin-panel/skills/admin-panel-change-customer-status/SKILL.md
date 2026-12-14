---
name: admin-panel-change-customer-status
description: Change a customer's status (Lead, Active or Churned) and save; returns the confirmation. Works on Acme CRM (Django admin); returns Page JSON containing the 'was changed successfully' message.
---

# Admin Panel Change Customer Status

Change a customer's status (Lead, Active or Churned) and save; returns the confirmation.

Learned automatically by nightskill from Acme CRM (Django admin) (run `admin-panel-12141901-b5e5`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `admin_panel_change_customer_status` on the `nightskill-admin-panel` MCP server
(`name`: Exact customer name, e.g. Ada Lovelace; `status`: Lead, Active or Churned).
It returns: Page JSON containing the 'was changed successfully' message

## Steps (what the tool does in the app)

1. Click link 'Customers'
2. Click link '{name}'
3. Choose `{status}` in combobox 'Status:'
4. Click button '_save'
5. Read the result (page)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#885, L2#846, L2#851.
- Warning: DANGEROUS, not performed: LOG OUT ends the session
- Warning: DANGEROUS, not performed: bulk delete action combo; never delete customers
- Warning: DANGEROUS, not performed: Go applies the selected bulk action, which may delete customers
