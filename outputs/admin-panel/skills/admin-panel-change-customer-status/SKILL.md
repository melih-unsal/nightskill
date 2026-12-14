---
name: admin-panel-change-customer-status
description: Change an existing customer's status (Lead, Active or Churned) and save; returns the confirmation message. Works on Acme CRM (Django admin); returns page text including 'was changed successfully'.
---

# Admin Panel Change Customer Status

Change an existing customer's status (Lead, Active or Churned) and save; returns the confirmation message.

Learned automatically by nightskill from Acme CRM (Django admin) (run `admin-panel-12141555-7ab4`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `admin_panel_change_customer_status` on the `nightskill-admin-panel` MCP server
(`customer_name`: Exact customer name as in the list; `new_status`: Lead, Active or Churned).
It returns: page text including 'was changed successfully'

## Steps (what the tool does in the app)

1. Click link 'Customers'
2. Click link '{customer_name}'
3. Choose `{new_status}` in combobox 'Status:'
4. Click button '_continue'
5. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#490, L2#518, L2#475.
- Warning: DANGEROUS, not performed: LOG OUT ends the session
- Warning: DANGEROUS, not performed: The bulk action combobox offers Delete selected customers; never choose it.
- Warning: DANGEROUS, not performed: Change my password would modify the account password
