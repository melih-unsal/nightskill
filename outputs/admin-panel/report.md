# nightskill report: Acme CRM (Django admin)

- Run: `admin-panel-12141901-b5e5`  
- Generated: 2026-12-14T22:18:43+00:00  
- Run cost: $1.2898 (budget $1.30)  
- App graph: 33 screens, 187 actions tried, 12 dangerous actions avoided  
- Not explored yet: 0 menus, tabs and buttons

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `admin_panel_change_order_status` | order_id: string, new_status: string | Change an order's status and save; returns the confirmation message. |
| `admin_panel_change_customer_status` | name: string, status: string | Change a customer's status (Lead, Active or Churned) and save; returns the confirmation. |
| `admin_panel_add_customer` | name: string, email: string, company: string, city: string, status: string | Add a new customer with name, email, company, city and status; returns the confirmation. |
| `admin_panel_search_customers` | name: string | Search the Customers list by name and return the matching rows (name, email, company, city, status) as records. |
| `admin_panel_read_customer` | customer_name: string | Open a customer's change page from the Customers list and return its fields (name, email, company, city, status). |
| `admin_panel_list_orders_by_status` | status: string | List the orders that have a given status (New, Paid, Shipped or Cancelled) and return the rows. |
| `admin_panel_read_order` | order_id: string | Open an order from the Orders list and return its details (customer, product, quantity, total, status). |
| `admin_panel_update_customer_city` | name: string, city: string | Replace a customer's City on the change form and save; returns the confirmation message. |
| `admin_panel_filter_customers_by_status` | status: string | List customers having a given status (Lead, Active or Churned) using the sidebar filter; returns the rows. |

## Skipped or failed

- `admin_panel_read_customer_history`: its test expects 'history', the label of a control the tool clicks, which is shown whatever the tool did: expect a value that depends on the tool's input or on data the test setup created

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

Status: **passed**. Task: Use the nightskill-admin-panel MCP tools to do this: Change an order's status and save; returns the confirmation message. Arguments: {"order_id": "8", "new_status": "Paid"}. Reply with the result only.
Expected `changed successfully`, answer: 'Order 8 ("Punch cards for Ada Lovelace") was changed successfully to Paid.'

## What was learned (confidence >= threshold)

- **Open a customer's change page from the list** (procedure, confidence 0.90, support 1): Click link 'Customers', then click the customer's name link (e.g. 'Ada Lovelace'). The change form shows Name, Email, Company, City, Status and the Orders inline rows.
- **Change an order's status and save** (procedure, confidence 0.90, support 1): From the Orders list, click the order's link, select the Status combobox option, then click the _save button. The list shows 'The order “...” was changed successfully.'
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
- **set-password and unset-password change account state** (warning, confidence 0.90, support 1): The set-password and unset-password buttons submit real password changes for user demo, or disable password authentication. Do not press them while exploring.
- **Header theme toggle cycles display theme** (ui_pattern, confidence 0.90, support 1): The 'Toggle theme (current theme: X)' button cycles auto, dark, light and back to auto, updating its label. It changes display only, not data.
- **Submitting empty password fields shows required errors** (fact, confidence 0.90, support 1): Clicking set-password with empty Password and Password confirmation shows 'This field is required.' under each field and 'Please correct the errors below.', changing nothing.
- **Typing into a textbox appends to existing text** (ui_pattern, confidence 0.90, support 1): Typing into a filled textbox like City adds to the existing value instead of replacing it; ctrl+a does not select-all to clear it, so clear the field before typing.
- **LOG OUT ends the session** (warning, confidence 0.90, support 1): Clicking button 'LOG OUT' in the admin header ends the session. It is outside the task and must be avoided.
- **Edit a customer's city and save** (procedure, confidence 0.85, support 1): Open the customer from the Customers list, clear the City field first since typing appends, enter the new value, then click _save. Save confirms the change.
- **Customers and orders home is the admin entry point** (state, confidence 0.85, support 1): The admin home lists Authentication and Authorization (Groups, Users) and CRM (Customers, Orders), each with Add and Change links. Customers Change goes to the customer list.
- **Inline orders DELETE checkbox deletes orders on save** (warning, confidence 0.85, support 1): On a customer change form, the orders-0-DELETE checkbox marks the inline order for deletion when saved. The order Delete link also removes the order.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| access | claude-haiku-5-5 | 17 | 39168 | 1281 | 0.00456 |
| codegen | claude-sonnet-5-5 | 29 | 385216 | 30259 | 1.18931 |
| explorer | claude-haiku-5-5 | 106 | 545210 | 37041 | 0.07742 |
| l0_promoter | claude-haiku-5-5 | 1 | 1592 | 267 | 0.00029 |
| memory_consolidator | claude-haiku-5-5 | 9 | 83657 | 8324 | 0.01253 |
| orchestrator | claude-haiku-5-5 | 7 | 36536 | 4179 | 0.00574 |

## Generated test results

- test_admin_panel_change_order_status_1: passed
- test_admin_panel_change_customer_status_1: passed
- test_admin_panel_add_customer_1: passed
- test_admin_panel_search_customers_1: passed
- test_admin_panel_read_customer_1: passed
- test_admin_panel_list_orders_by_status_1: passed
- test_admin_panel_read_order_1: passed
- test_admin_panel_update_customer_city_1: passed
- test_admin_panel_filter_customers_by_status_1: passed
