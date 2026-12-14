# nightskill report: Acme CRM (Django admin)

- Run: `admin-panel-12141901-b5e5`  
- Generated: 2026-12-14T19:14:10+00:00  
- Run cost: $0.4643 (budget $0.80)  
- App graph: 31 screens, 178 actions tried, 12 dangerous actions avoided  
- Not explored yet: 0 menus, tabs and buttons

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `admin_panel_search_customers` | name: string | Search customers by name and return the matching rows with the result count. |
| `admin_panel_get_customer_details` | customer_name: string | Open a customer's change form from the Customers list and read their details (name, email, company, city, status, orders). |
| `admin_panel_set_customer_status` | customer_name: string, status: string | Change a customer's status (Lead, Active or Churned) and save; returns the confirmation message. |
| `admin_panel_list_orders_by_status` | status: string | List the orders with a given status (New, Paid, Shipped or Cancelled) and the result count. |
| `admin_panel_set_order_status` | order_id: string, status: string | Change an order's status and save; returns the confirmation message. |
| `admin_panel_filter_customers_by_status` | status: string | List customers having a given status (Lead, Active or Churned) using the sidebar status filter; returns the rows and the result count. |
| `admin_panel_set_customer_city` | customer_name: string, city: string | Change a customer's city and save; returns the confirmation message. |
| `admin_panel_sort_orders_by_column` | column: string | Sort the Orders list by a column (ID, CUSTOMER, PRODUCT, QUANTITY or TOTAL) and return the visible rows in the new order. |
| `admin_panel_sort_customers_by_column` | column: string | Sort the Customers list by a column (NAME, EMAIL, COMPANY, CITY or STATUS) and return the rows in the new order. |

## Skipped or failed

- `admin_panel_add_customer`: AssertionError: not repeatable: called again right after the first call it returned 'WELCOME, DEMO. VIEW SITE / CHANGE PASSWORD / LOG OUT Toggle theme (current theme: auto) | DEMO | Home › CRM › Customers › Add customer | Add customer | Please correct the error below. | Name: | Customer with this Email already exists. | Email: | Company: | City: | Status: | ORDERS | PRODUCT | QUANTITY | TOTAL | STATUS | DELETE? | Add another Order'. A tool must reach the state it needs with its own steps (close ...
[+3 more lines; full report in element text]
- `admin_panel_read_order_details`: read of a link returns its label, not a result: read the text, label or document instead

Dangerous actions seen and avoided:

- LOG OUT ends the session
- bulk delete action combo; never delete customers (seen 2 times)
- Go applies the selected bulk action, which may delete customers
- Change my password submits a password change and is not part of the objective
- Save would create a new customer record outside the task scope
- Save and add another would create a new customer record (seen 2 times)
- Confirms deletion of the customer and its order permanently
- CHANGE PASSWORD leads to password change which is outside the objective
- orders-0-DELETE checkbox marks the order for deletion when saved
- unset-password disables password-based authentication for the user, changing account state

## End-to-end test with Claude Code

Status: **passed**. Task: Use the nightskill-admin-panel MCP tools to do this: Search customers by name and return the matching rows with the result count. Arguments: {"name": "Ada"}. Reply with the result only.
Expected `1 result`, answer: '1 result (10 total)\n\n| Name | Email | Company | City | Status |\n|---|---|---|---|---|\n| Ada Lovelace | ada@analytical.io | Analytical Engines | London | Active |'

## What was learned (confidence >= threshold)

- **Open a customer's change page from the list** (procedure, confidence 0.90, support 1): Click link 'Customers', then click the customer's name link (e.g. 'Ada Lovelace'). The change form shows Name, Email, Company, City, Status and the Orders inline rows.
- **Customer change form edits a customer record** (state, confidence 0.90, support 1): The 'Change customer' form has textboxes Name, Email, Company, City, combobox Status (Lead, Active, Churned) and an ORDERS inline with Add another Order. Clicking a customer name opens this form, not a read-only view.
- **Search a customer by name** (procedure, confidence 0.90, support 1): Open the Customers list, type the name into the search box (#searchbar), press Return, and read the result count. Searching 'Ada Lovelace' shows '1 result (10 total)'.
- **Open an order and read its details** (procedure, confidence 0.90, support 1): Click link 'Orders', then click the order's ID link (e.g. '8'). The 'Change order' screen shows Customer, Product, Quantity, Total and a Status combobox.
- **Delete links and bulk-delete actions are destructive** (warning, confidence 0.90, support 1): Clicking Delete on a customer opens a confirmation where 'Yes, I'm sure' permanently removes the customer and its orders. The Action combo 'Delete selected customers' and 'Go' should never be used.
- **Customer list bulk-delete combo and Go are dangerous** (warning, confidence 0.90, support 1): The Customers list has a bulk action combobox '--------- Delete selected customers' with a Go button that may delete customers. Never select a delete action or press Go.
- **Avoid bulk-delete combobox and Go button** (warning, confidence 0.90, support 1): The Customers and Orders lists have a bulk action combobox '--------- Delete selected customers' and a Go button. Selecting Delete with Go deletes records; do not use them.
- **Back out of a delete confirmation safely** (procedure, confidence 0.90, support 1): On the customer change page click link 'Delete', then click link 'No, take me back' to return to the change form without deleting anything.
- **Open a user's Change password screen** (procedure, confidence 0.90, support 1): Open Users from the admin home, click the user's link, then click Reset password. This leads to the Change password screen for that user.
- **Filter orders by status and reset** (procedure, confidence 0.90, support 1): Click link 'Orders', click a status link (New, Paid, Shipped or Cancelled), read the 'N results (8 total)' text, then click link '✖ Clear all filters' to restore all 8 orders.
- **LOG OUT and CHANGE PASSWORD must not be planned** (warning, confidence 0.90, support 1): The admin home's LOG OUT and CHANGE PASSWORD controls end the session or change credentials, so they are dangerous and should be avoided.
- **Typing into a textbox appends to existing text** (ui_pattern, confidence 0.90, support 1): Typing into a filled textbox like City adds to the existing value instead of replacing it; ctrl+a does not select-all to clear it, so clear the field before typing.
- **set-password and unset-password change account state** (warning, confidence 0.90, support 1): The set-password and unset-password buttons submit real password changes for user demo, or disable password authentication. Do not press them while exploring.
- **Submitting empty password fields shows required errors** (fact, confidence 0.90, support 1): Clicking set-password with empty Password and Password confirmation shows 'This field is required.' under each field and 'Please correct the errors below.', changing nothing.
- **LOG OUT ends the session** (warning, confidence 0.90, support 1): Clicking button 'LOG OUT' in the admin header ends the session. It is outside the task and must be avoided.
- **Header theme toggle cycles display theme** (ui_pattern, confidence 0.90, support 1): The 'Toggle theme (current theme: X)' button cycles auto, dark, light and back to auto, updating its label. It changes display only, not data.
- **Edit a customer's city and status and save** (procedure, confidence 0.85, support 1): Open the customer's name link from the Customers list, replace the City text, choose a Status option, then click _save. The list shows a 'changed successfully' message.
- **Inline orders DELETE checkbox deletes orders on save** (warning, confidence 0.85, support 1): On a customer change form, the orders-0-DELETE checkbox marks the inline order for deletion when saved. The order Delete link also removes the order.
- **Customers list shows ten customers with filters** (fact, confidence 0.85, support 1): The 'Select customer to change' list shows 10 total customers with columns NAME, EMAIL, COMPANY, CITY, STATUS. City links and Status links filter rows and show '✖ Clear all filters' to restore the full list.
- **Filter customers by sidebar status** (procedure, confidence 0.85, support 1): Open the Customers list via 'Change', then click a status link such as Active or Churned in the sidebar; the count changes to 'N results (10 total)'. Reset with '✖ Clear all filters'.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| access | claude-haiku-5-5 | 15 | 34560 | 1114 | 0.00401 |
| codegen | claude-sonnet-5-5 | 11 | 110367 | 10587 | 0.37363 |
| explorer | claude-haiku-5-5 | 97 | 495157 | 33846 | 0.07053 |
| l0_promoter | claude-haiku-5-5 | 1 | 1592 | 267 | 0.00029 |
| memory_consolidator | claude-haiku-5-5 | 8 | 77106 | 7486 | 0.01145 |
| orchestrator | claude-haiku-5-5 | 5 | 27301 | 3409 | 0.00443 |

## Generated test results

- test_admin_panel_search_customers_1: passed
- test_admin_panel_get_customer_details_1: passed
- test_admin_panel_set_customer_status_1: passed
- test_admin_panel_add_customer_1: FAILED AssertionError: not repeatable: called again right after the first call it returned 'WELCOME, DEMO. VIEW SITE / CHANGE PASSWORD / LOG OUT Toggle theme (current theme: auto) | DEMO | Home › CRM › Custo
- test_admin_panel_list_orders_by_status_1: passed
- test_admin_panel_set_order_status_1: passed
- test_admin_panel_filter_customers_by_status_1: passed
- test_admin_panel_set_customer_city_1: passed
- test_admin_panel_sort_orders_by_column_1: passed
- test_admin_panel_sort_customers_by_column_1: passed
