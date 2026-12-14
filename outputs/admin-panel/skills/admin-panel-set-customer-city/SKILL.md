---
name: admin-panel-set-customer-city
description: Change a customer's city and save; returns the confirmation message. Works on Acme CRM (Django admin); returns Confirmation message that the customer was changed successfully.
---

# Admin Panel Set Customer City

Change a customer's city and save; returns the confirmation message.

Learned automatically by nightskill from Acme CRM (Django admin) (run `admin-panel-12141901-b5e5`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `admin_panel_set_customer_city` on the `nightskill-admin-panel` MCP server
(`customer_name`: Customer name as in the list; `city`: New city).
It returns: Confirmation message that the customer was changed successfully

## Steps (what the tool does in the app)

1. Click link 'Customers'
2. Click link '{customer_name}'
3. Type `{city}` into textbox 'City:' (replacing its content)
4. Click button '_save'
5. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#876, L2#869, L2#885.
- Warning: DANGEROUS, not performed: LOG OUT ends the session
- Warning: DANGEROUS, not performed: bulk delete action combo; never delete customers
- Warning: DANGEROUS, not performed: Go applies the selected bulk action, which may delete customers
