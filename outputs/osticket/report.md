# nightskill report: osTicket

- Run: `osticket-12172049-2ded`  
- Generated: 2026-12-17T21:19:39+00:00  
- Run cost: $0.3827 (budget $3.00)  
- App graph: 95 screens, 339 actions tried, 65 dangerous actions avoided  
- Not explored yet: 0 menus, tabs and buttons

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `osticket_list_answered_tickets` | - | Use to list tickets in the Answered sub-queue of Open tickets. Returns the table rows. |
| `osticket_search_tickets` | query: string | Use to search tickets by a keyword query from the staff panel. Returns the matching ticket rows. |
| `osticket_list_organizations` | - | Use to list organizations in the staff panel. Returns the organization rows (Name, Users, Created, Last Updated). |
| `osticket_list_users` | column: string | Use to list all users in the User Directory sorted by a column (Name, Status, Created, Updated). Returns the user rows. |
| `osticket_list_open_tickets` | - | List tickets in the Open queue (ticket number, last updated, subject, from, priority, assigned to). Returns table rows as JSON. |
| `osticket_list_closed_tickets` | - | List tickets in the Closed queue. Returns table rows as JSON. |

## Skipped or failed

- `osticket_read_ticket`: AssertionError: got '{"title": "Ticket #554373", "items": ["Post Reply", "Post Internal Note", "Recipients: \\"Sara Nilsson\\" <sara@adatum.example>", "Collaborators", "Reply To: All Active Recipients", "Response: Select a canned response Select a canned response", "Drop files here or choose them",  (fix rejected: placeholder {ticket_id} is not a parameter)
- `osticket_search_users`: AssertionError: got '[{"ticket": "289830", "last_updated": "12/17/26 6:25 PM", "status": "Open", "subject": "API returns 500 on large uploads", "department": "Maintenance", "assignee": ""}]'
assert False
 +  where False = check('[{"ticket": "289830", "last_updated": "12/17/26 6:25 PM", "status": "Op (fix rejected: placeholder {query} is not a parameter)
- `osticket_read_user_record`: AssertionError: got '{"title": "osTicket :: Staff Control Panel", "rows": [{"ticket": "289830", "last_updated": "12/17/26 6:25 PM", "status": "Open", "subject": "API returns 500 on large uploads", "department": "Maintenance", "assignee": ""}], "status": ["Created: 12/17/26 6:25 PM", "Updated: 12/17/ (fix rejected: placeholder {user_id} is not a parameter)
- `osticket_list_closed_tickets_by_period`: fastmcp.exceptions.ToolError: Error calling tool 'osticket_list_closed_tickets_by_period': click failed: TimeoutError: Locator.scroll_into_view_if_needed: Timeout 3995ms exceeded. ... n | - waiting 20ms | 2 × waiting for element to be stable | - element is not visible | - retrying scroll into view a (fix rejected: placeholder {period} is not a parameter)
- `osticket_read_dashboard`: AssertionError: got '{"title": "osTicket :: Staff Control Panel", "fields": {"Last month": "", "Up to today One Week Two Weeks One Month One Quarter": "Up to today"}, "rows": [{"department": "Support", "opened": "6", "assigned": "0", "overdue": "0", "closed": "1", "reopened": "0", "deleted": "0", "service_time": "2.0", "response_time": "0.0"}, {"department": "Maintenance", "opened": "4", "assigned": "0", "overdue": "0", "closed": "0", "reopened": "0", "deleted": "0", "service_time": "0.0", "resp...
[+3 more lines; full report in element text]
- `osticket_post_internal_note`: parameter body is never used by a step, so the value a caller gives is ignored: put {body} where the steps type or click it (click_each_char for a keypad), or drop the parameter
- `osticket_read_ticket_edit_form`: no test case
- `osticket_read_ticket_requester`: no test case

Dangerous actions seen and avoided:

- Log Out ends the staff session
- Mass delete of tickets is destructive (seen 5 times)
- Post Reply sends an email to the customer outside the sandbox
- Reset clears the reply form draft
- Ticket Status combobox in the reply form can close/resolve the ticket when posted; do not change it
- Change Status opens a status change that can close the ticket
- #tickets-delete permanently deletes tickets
- HTML toggle rewrites the note source; not needed, avoid during exploration
- Delete permanently removes tickets (seen 2 times)
- Save Search persists a saved search change to the staff account
- Print sends the ticket to a printer, outside the sandbox
- Delete User removes the user permanently

## End-to-end test with Claude Code

Status: **passed**. Task: Use the nightskill-osticket MCP tools to do this: Use to list tickets in the Answered sub-queue of Open tickets. Returns the table rows. Arguments: {}. Reply with the result only.
Expected `Invoice 4471 shows the wrong amount`, answer: '| Ticket | Last updated | Subject | From | Priority | Assigned to |\n|---|---|---|---|---|---|\n| 315580 | 12/17/26 6:25 PM | Invoice 4471 shows the wrong amount | Tom Becker | Normal | (unassigned) |\n| 554373 | 12/17/26 6:25 PM | How do I add a second admin? | Sara Nilsson | Normal | (unassigned) |'

## What was learned (confidence >= threshold)

- **Open a ticket and read its thread** (procedure, confidence 0.90, support 1): In the Open queue, click the ticket subject link to open tickets.php?id=N, showing the thread with poster name and timestamp followed by the message body.
- **Save Search and mass actions alter data** (warning, confidence 0.90, support 1): Save Search persists a search to the staff account. Mass actions such as Delete, Merge and Transfer permanently change tickets and must not be used. Cancel leaves the dialog unchanged.
- **Log Out ends the staff session** (warning, confidence 0.90, support 1): The Log Out link ends the staff session and must not be clicked during exploration.
- **Reach the Answered sub-queue of Open tickets** (procedure, confidence 0.90, support 1): From the staff panel, click Tickets, then Open, then the Answered sub-queue link. The Answered queue lists tickets with Ticket, Last Updated, Subject, From, Priority and Assigned To columns.
- **Change user's Continue reassigns the ticket owner** (warning, confidence 0.90, support 1): On the Change user dialog, Continue reassigns the ticket's user and saves the change; Cancel leaves the user unchanged.
- **Mass action links on queues change or delete tickets** (warning, confidence 0.90, support 1): Merge, Transfer, Delete and Link mass actions on the Open and Closed queues alter or permanently remove tickets. Do not use them while exploring.
- **Update User saves changes system-wide** (warning, confidence 0.90, support 1): The Edit User form warns that updates are reflected system-wide; Update User modifies the user record globally and should not be pressed during exploration.
- **User record Delete User is permanent** (warning, confidence 0.90, support 1): The user record header has Delete User and Register links. Delete User removes the user permanently and must not be clicked during directory browsing.
- **Delete and mass actions are destructive** (warning, confidence 0.90, support 1): Mass action links Delete, Change Status, Assign, Merge, Link and Transfer act on checked tickets, and Delete removes tickets permanently. Avoid them; the HTML toggle in the note editor also rewrites note source.
- **Users directory lists all user accounts** (state, confidence 0.90, support 1): The Users page (users.php) lists users with Name, Status, Created and Updated columns, plus a search box and Add User and Import links. Most users show Guest status and 12/17/26 dates.
- **Delete User, Register and note Create are dangerous** (warning, confidence 0.90, support 1): Delete User and Register on the user record, Create Account, and the note editor's Create button change data permanently; avoid them when only reading records.
- **Kevin Park user record shows core fields** (fact, confidence 0.90, support 1): Kevin Park's record lists Email kevin@relecloud.example, no organization (Add Organization link), Status Guest, and Created and Updated 12/17/26 6:25 PM.
- **Add User submits an incomplete form and errors** (warning, confidence 0.90, support 1): Clicking Add User with empty fields shows required-field errors for Email Address and Full Name and 'Error adding user - Please try again!'. Do not press Add User; Cancel leaves the form unchanged.
- **Kevin Park has one open ticket 289830** (fact, confidence 0.90, support 1): The Tickets tab of Kevin Park's record lists ticket 289830 'API returns 500 on large uploads', Open, Maintenance, with an Export link.
- **Mass actions can delete or alter tickets** (warning, confidence 0.90, support 1): Change Status, Assign, Merge, Link, Transfer and Delete act on checked tickets; Delete permanently removes tickets and must never be used.
- **Closed queue date filters show counts for each range** (fact, confidence 0.90, support 1): The Closed queue dropdown offers Today, Yesterday, This Week, This Month, This Quarter and This Year. Today shows 4 closed tickets; Yesterday shows 0 and returns zero results.
- **Ticket #554373 is an open ticket from Sara Nilsson** (fact, confidence 0.90, support 1): Ticket #554373 'How do I add a second admin?' was posted by Sara Nilsson on 12/17/26 6:25 PM with message 'We need another admin for our team.' It appears in the Open queue.
- **Delete User removes the user permanently** (warning, confidence 0.90, support 1): The Delete User link on a user record removes that user permanently. Delete User and Register must not be clicked during exploration.
- **Ticket view has Collaborators and Change user actions** (fact, confidence 0.90, support 1): The ticket view has a Collaborators link opening a collaborator selection panel, and a Change user action opening a 'Change user for ticket' dialog with a search box and Cancel button.
- **Users directory is reached from staff side menu** (fact, confidence 0.90, support 1): The Users link in the Staff Control Panel side menu opens the User Directory with a query box, Add User, Import, and sortable Name, Status, Created, Updated columns.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| memory_consolidator | claude-haiku-5-5 | 17 | 168132 | 16157 | 0.02489 |
| access | claude-haiku-5-5 | 16 | 39127 | 936 | 0.00438 |
| orchestrator | claude-haiku-5-5 | 8 | 48107 | 4133 | 0.00688 |
| explorer | claude-haiku-5-5 | 184 | 1059919 | 73372 | 0.15166 |
| codegen | claude-sonnet-5-5 | 4 | 63517 | 4803 | 0.19319 |
| vision_fallback | claude-haiku-5-5 | 3 | 6408 | 2160 | 0.00172 |

## Generated test results

- test_osticket_list_open_tickets_1: passed
- test_osticket_list_answered_tickets_1: passed
- test_osticket_list_closed_tickets_1: passed
- test_osticket_read_ticket_1: FAILED AssertionError: got '{"title": "Ticket #554373", "items": ["Post Reply", "Post Internal Note", "Recipients: \\"Sara Nilsson\\" <sara@adatum.example>", "Collaborators", "Reply To: All Active Recipients
- test_osticket_search_users_1: FAILED AssertionError: got '[{"ticket": "289830", "last_updated": "12/17/26 6:25 PM", "status": "Open", "subject": "API returns 500 on large uploads", "department": "Maintenance", "assignee": ""}]'
assert Fa
- test_osticket_read_user_record_1: FAILED AssertionError: got '{"title": "osTicket :: Staff Control Panel", "rows": [{"ticket": "289830", "last_updated": "12/17/26 6:25 PM", "status": "Open", "subject": "API returns 500 on large uploads", "de
- test_osticket_search_tickets_1: passed
- test_osticket_list_closed_tickets_by_period_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'osticket_list_closed_tickets_by_period': click failed: TimeoutError: Locator.scroll_into_view_if_needed: Timeout 3995ms exceeded. ... n | - waiting 20
- test_osticket_list_organizations_1: passed
- test_osticket_list_users_1: passed
- test_osticket_read_dashboard_1: FAILED AssertionError: got '{"title": "osTicket :: Staff Control Panel", "fields": {"Last month": "", "Up to today One Week Two Weeks One Month One Quarter": "Up to today"}, "rows": [{"department": "Support"
