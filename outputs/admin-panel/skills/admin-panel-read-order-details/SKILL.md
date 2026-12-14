---
name: admin-panel-read-order-details
description: Open an order's change form and read its fields (customer, product, quantity, total, status) without modifying it. Works on Acme CRM (Django admin); returns Text of the order change form.
---

# Admin Panel Read Order Details

Open an order's change form and read its fields (customer, product, quantity, total, status) without modifying it.

Learned automatically by nightskill from Acme CRM (Django admin) (run `admin-panel-12141555-7ab4`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `admin_panel_read_order_details` on the `nightskill-admin-panel` MCP server
(`order_id`: Order ID such as 4).
It returns: Text of the order change form

## Steps (what the tool does in the app)

1. Open the page `/admin/crm/order/` of the app
2. Click link '{order_id}'
3. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#539, L2#523, L2#498.
- Warning: DANGEROUS, not performed: LOG OUT ends the session
- Warning: DANGEROUS, not performed: The bulk action combobox offers Delete selected customers; never choose it.
- Warning: DANGEROUS, not performed: Change my password would modify the account password
