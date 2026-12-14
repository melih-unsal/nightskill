---
name: admin-panel-read-customer-history
description: Open a customer's HISTORY page and return the change log text. Works on Acme CRM (Django admin); returns Text of the change history page for the customer.
---

# Admin Panel Read Customer History

Open a customer's HISTORY page and return the change log text.

Learned automatically by nightskill from Acme CRM (Django admin) (run `admin-panel-12141555-7ab4`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `admin_panel_read_customer_history` on the `nightskill-admin-panel` MCP server
(`customer_name`: Exact name of the customer, e.g. Ada Lovelace).
It returns: Text of the change history page for the customer

## Steps (what the tool does in the app)

1. Open the page `/admin/crm/customer/` of the app
2. Click link '{customer_name}'
3. Click link 'HISTORY'
4. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#465.
- Warning: DANGEROUS, not performed: LOG OUT ends the session
- Warning: DANGEROUS, not performed: The bulk action combobox offers Delete selected customers; never choose it.
- Warning: DANGEROUS, not performed: Change my password would modify the account password
