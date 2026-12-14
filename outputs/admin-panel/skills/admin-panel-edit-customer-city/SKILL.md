---
name: admin-panel-edit-customer-city
description: Replace the city of an existing customer and save. Returns the success message from the customer list. Works on Acme CRM (Django admin); returns Page text including the 'was changed successfully' confirmation message.
---

# Admin Panel Edit Customer City

Replace the city of an existing customer and save. Returns the success message from the customer list.

Learned automatically by nightskill from Acme CRM (Django admin) (run `admin-panel-12141555-7ab4`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `admin_panel_edit_customer_city` on the `nightskill-admin-panel` MCP server
(`customer_name`: Exact name of the customer, e.g. Ada Lovelace; `new_city`: New city value).
It returns: Page text including the 'was changed successfully' confirmation message

## Steps (what the tool does in the app)

1. Open the page `/admin/crm/customer/` of the app
2. Click link '{customer_name}'
3. Type `{new_city}` into textbox 'City:' (replacing its content)
4. Click button '_save'
5. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#473, L2#465, L2#469.
- Warning: DANGEROUS, not performed: LOG OUT ends the session
- Warning: DANGEROUS, not performed: The bulk action combobox offers Delete selected customers; never choose it.
- Warning: DANGEROUS, not performed: Change my password would modify the account password
