---
name: admin-panel-update-customer-city
description: Replace a customer's City on the change form and save; returns the confirmation message. Works on Acme CRM (Django admin); returns Page JSON containing the 'changed successfully' confirmation.
---

# Admin Panel Update Customer City

Replace a customer's City on the change form and save; returns the confirmation message.

Learned automatically by nightskill from Acme CRM (Django admin) (run `admin-panel-12141901-b5e5`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `admin_panel_update_customer_city` on the `nightskill-admin-panel` MCP server
(`name`: Customer name as in the Customers list; `city`: New city).
It returns: Page JSON containing the 'changed successfully' confirmation

## Steps (what the tool does in the app)

1. Click link 'Customers'
2. Click link '{name}'
3. Type `{city}` into textbox 'City:' (replacing its content)
4. Click button '_save'
5. Read the result (page)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#876, L2#869, L2#885.
- Warning: DANGEROUS, not performed: LOG OUT ends the session
- Warning: DANGEROUS, not performed: bulk delete action combo; never delete customers
- Warning: DANGEROUS, not performed: Go applies the selected bulk action, which may delete customers
