# nightskill report: Acme CRM (Django admin)

- Run: `admin-panel-12141555-7ab4`  
- Generated: 2026-12-14T16:35:32+00:00  
- Run cost: $0.4570 (budget $0.80)  
- App graph: 38 screens, 205 actions tried, 10 dangerous actions avoided  
- Not explored yet: 0 menus, tabs and buttons

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `admin_panel_search_customers` | name: string | Search the Acme CRM customer list by name and return the matching rows (name, email, company, city, status). Use to find a customer or check whether one exists. |
| `admin_panel_change_customer_status` | customer_name: string, new_status: string | Change an existing customer's status (Lead, Active or Churned) and save; returns the confirmation message. |
| `admin_panel_read_customer_details` | customer_name: string | Open a customer's change form and return its details (name, email, company, city, status). |
| `admin_panel_list_orders_by_status` | status: string | List the orders having a given status (New, Paid, Shipped or Cancelled). |
| `admin_panel_change_order_status` | order_id: string, new_status: string | Change an order's status and save; returns the confirmation message. |
| `admin_panel_filter_customers_by_status` | status: string | List the customers having a given status (Lead, Active, Churned) using the By status filter on the Customers list. Returns the result count and matching rows. |
| `admin_panel_read_order_status_counts` | - | Show per-status order totals (New, Paid, Shipped, Cancelled) on the Orders list using Show counts. |
| `admin_panel_read_order_details` | order_id: string | Open an order's change form and read its fields (customer, product, quantity, total, status) without modifying it. |
| `admin_panel_sort_customers` | column: string | Sort the customer list by a column header (NAME, EMAIL, COMPANY, CITY or STATUS) and return the reordered rows. |
| `admin_panel_edit_customer_city` | customer_name: string, new_city: string | Replace the city of an existing customer and save. Returns the success message from the customer list. |
| `admin_panel_read_customer_history` | customer_name: string | Open a customer's HISTORY page and return the change log text. |
| `admin_panel_search_orders` | query: string | Search the Orders list using the search box and return the matching order rows. |
| `admin_panel_filter_customers_by_city` | city: string | Filter the Customers list by a city link such as Boston and return the result count and rows. |

## Skipped or failed

- `admin_panel_add_customer`: AssertionError: not repeatable: called again right after the first call it returned 'WELCOME, DEMO. VIEW SITE / CHANGE PASSWORD / LOG OUT Toggle theme (current theme: auto) | DEMO | Home › CRM › Customers › Add customer | Add customer | Please correct the error below. | Name: | Customer with this Email already exists. | Email: | Company: | City: | Status: | ORDERS | PRODUCT | QUANTITY | TOTAL | STATUS | DELETE? | Add another Order'. A tool must reach the state it needs with its own steps (close ...
[+3 more lines; full report in element text]

Dangerous actions seen and avoided:

- LOG OUT ends the session
- The bulk action combobox offers Delete selected customers; never choose it.
- Change my password would modify the account password
- 'Yes, I'm sure' permanently deletes the customer; the task forbids deleting anything
- DELETE checkbox marks the order for deletion
- CHANGE PASSWORD modifies the account password
- Action combobox offers Delete selected orders, which deletes checked orders
- Go button runs the bulk delete action
- Reset password changes the user's password

## End-to-end test with Claude Code

Status: **passed**. Task: Use the nightskill-admin-panel MCP tools to do this: Search the Acme CRM customer list by name and return the matching rows (name, email, company, city, status). Use to find a customer or check whether one exists. Arguments: {"name": "Ada Lovelace"}. Reply with the result only.
Expected `Ada Lovelace`, answer: '| Name | Email | Company | City | Status |\n|---|---|---|---|---|\n| Ada Lovelace | ada@analytical.io | Analytical Engines | London | Active |'

## What was learned (confidence >= threshold)

- **Add a customer through the admin form** (procedure, confidence 0.90, support 1): Open Customers, click ADD CUSTOMER, type Name and Email, optionally City and Status, then click _save. The list shows a success message and the new row.
- **Change an order's status and confirm success message** (procedure, confidence 0.90, support 1): Open Orders, click the order id link, choose a value in the Status combobox, click _save, then confirm the 'was changed successfully' message appears in the order list.
- **Customer list shows ten customers with five columns** (fact, confidence 0.90, support 1): The customer list at /admin/crm/customer/ shows 10 customers total with columns NAME, EMAIL, COMPANY, CITY and STATUS. Customer names link to change forms.
- **Orders status filter counts** (fact, confidence 0.90, support 1): The Orders list has status filter links New, Paid, Shipped, Cancelled and All showing counts such as 'New (3)' and '8 total'. Clicking a status shows matching results with a Clear all filters link.
- **Search the customer list by name** (procedure, confidence 0.90, support 1): Open Customers, type the name into the search textbox, click the search button. Results narrow to matching rows, e.g. Ada Lovelace yields 1 result out of 10.
- **Customers list filters by status and location** (fact, confidence 0.90, support 1): The By status button offers Lead, Active, Churned plus All; location links such as Boston narrow the list and show a Clear all filters link.
- **Bulk delete and DELETE checkboxes destroy data** (warning, confidence 0.90, support 1): The bulk combobox '--------- Delete selected customers', the order DELETE checkboxes and the Delete link with 'Yes, I'm sure' permanently remove data; the task forbids deleting anything.
- **Delete links and bulk delete are destructive** (warning, confidence 0.90, support 1): The order Delete link, the 'Delete selected orders' action with Go, and per-row checkboxes remove orders. Do not use them while exploring; they destroy data.
- **Bulk delete action is dangerous** (warning, confidence 0.90, support 1): The 'Delete selected customers' and 'Delete selected orders' combobox with its Go button destroy data; never use them for status work.
- **LOG OUT ends the session and Change my password alters the account** (warning, confidence 0.90, support 1): LOG OUT ends the session and must not be used. Change my password on the password page modifies the account password. Avoid both.
- **Replace city text by clearing the field first** (procedure, confidence 0.90, support 1): Typing into textbox 'City:' appends to existing text rather than replacing it. Select all existing text in City first, then type the new city, then click _save.
- **Saving a form returns to the list with confirmation** (ui_pattern, confidence 0.85, support 1): After _save on the add or change form, the app redirects to the customer list and shows a success listitem naming the customer.
- **Change an order's status from the list** (procedure, confidence 0.85, support 1): Open an order from the Orders list, select the new value in the Status combobox, click _save, then read the Status column in the list to confirm the change.
- **Order change form fields** (fact, confidence 0.85, support 1): Order change pages show Customer combobox, Product, Quantity and Total textboxes, a Status combobox, and a HISTORY link, opened from the order's ID link in the Orders list.
- **Edit and save an existing customer** (procedure, confidence 0.85, support 1): Open a customer from the list, change fields such as City or Status, then click _save. The list confirms the change; the history link shows the change log.
- **Save buttons differ in where they return** (ui_pattern, confidence 0.85, support 1): _save returns to the customer list, _continue stays on the change form with a success message, and _addanother saves and opens a new form. Save buttons persist edits as confirmed.
- **Users and groups are off-task admin screens** (state, confidence 0.85, support 1): Authentication and Authorization screens (Groups, Users, Add group) do not change customer or order status and are not needed for the status task.
- **Show counts reveals per-status totals** (fact, confidence 0.85, support 1): The 'Show counts' link adds facets to the order list, displaying New (2), Paid (1), Shipped (5), Cancelled (0) so status totals are visible without filtering.
- **Status combobox changes were not verified** (warning, confidence 0.80, support 1): Selecting a value in the Status combobox produced no visible change, so the new value was never confirmed in the list's STATUS column before saving.
- **Status combobox in list may not save** (warning, confidence 0.80, support 1): Choosing a value in the inline Status combobox of the Select order to change list showed no visible change; verify the new status by reading the list after saving.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| orchestrator | claude-haiku-5-5 | 5 | 24741 | 2478 | 0.00371 |
| access | claude-haiku-5-5 | 10 | 23040 | 777 | 0.00269 |
| explorer | claude-haiku-5-5 | 87 | 449671 | 31907 | 0.06489 |
| codegen | claude-sonnet-5-5 | 13 | 115915 | 8176 | 0.37452 |
| memory_consolidator | claude-haiku-5-5 | 8 | 77874 | 6756 | 0.01117 |

## Generated test results

- test_admin_panel_add_customer_1: FAILED AssertionError: not repeatable: called again right after the first call it returned 'WELCOME, DEMO. VIEW SITE / CHANGE PASSWORD / LOG OUT Toggle theme (current theme: auto) | DEMO | Home › CRM › Custo
- test_admin_panel_search_customers_1: passed
- test_admin_panel_change_customer_status_1: passed
- test_admin_panel_read_customer_details_1: passed
- test_admin_panel_list_orders_by_status_1: passed
- test_admin_panel_change_order_status_1: passed
- test_admin_panel_filter_customers_by_status_1: passed
- test_admin_panel_read_order_status_counts_1: passed
- test_admin_panel_read_order_details_1: passed
- test_admin_panel_sort_customers_1: passed
- test_admin_panel_edit_customer_city_1: passed
- test_admin_panel_read_customer_history_1: passed
- test_admin_panel_search_orders_1: passed
- test_admin_panel_filter_customers_by_city_1: passed
- test_admin_panel_add_customer_2: FAILED AssertionError: not repeatable: called again right after the first call it returned 'WELCOME, DEMO. VIEW SITE / CHANGE PASSWORD / LOG OUT Toggle theme (current theme: auto) | DEMO | Home › CRM › Custo
