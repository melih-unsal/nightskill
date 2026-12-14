---
name: admin-panel-read-order
description: Open an order from the Orders list and return its details (customer, product, quantity, total, status). Works on Acme CRM (Django admin); returns JSON record with the order's Customer, Product, Quantity, Total and Status fields.
---

# Admin Panel Read Order

Open an order from the Orders list and return its details (customer, product, quantity, total, status).

Learned automatically by nightskill from Acme CRM (Django admin) (run `admin-panel-12141901-b5e5`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `admin_panel_read_order` on the `nightskill-admin-panel` MCP server
(`order_id`: Order ID shown in the Orders list, e.g. 8).
It returns: JSON record with the order's Customer, Product, Quantity, Total and Status fields

## Steps (what the tool does in the app)

1. Click link 'Orders'
2. Click link '{order_id}'
3. Read the result (fields)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#858, L2#896.
- Warning: DANGEROUS, not performed: LOG OUT ends the session
- Warning: DANGEROUS, not performed: bulk delete action combo; never delete customers
- Warning: DANGEROUS, not performed: Go applies the selected bulk action, which may delete customers
