# nightskill report: EspoCRM

- Run: `espocrm-12171951-629d`  
- Generated: 2026-12-17T20:14:31+00:00  
- Run cost: $0.2951 (budget $3.00)  
- App graph: 67 screens, 181 actions tried, 13 dangerous actions avoided  
- Not explored yet: 27 menus, tabs and buttons (button 'Font Size', button 'Line Height', button 'More Color', button 'Paragraph', button 'Recent Color' and 22 more)

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `espocrm_search_account` | name: string | Search the Accounts list by name and return the matching account rows (name, type, country). |
| `espocrm_list_cases` | - | Open the Cases list and return the case rows (name, number, status, priority, account). |
| `espocrm_open_account` | account_name: string | Open the detail view of an account from a search result list that is already showing, then return its fields. Use after espocrm_search_account has filtered the Accounts list by name. |
| `espocrm_list_contacts` | - | Open the Contacts list and return its rows (name, account, email, phone). |
| `espocrm_list_leads` | - | Open the Leads list and return its rows (name, status, email, assigned user, created at). |
| `espocrm_open_case` | case_name: string | Open a case's detail view from the Cases list by its name and return its fields (status, account, priority, description). |
| `espocrm_list_account_cases` | account_name: string | Open an account's detail view and return the cases listed in its Support tab. |
| `espocrm_sort_opportunities_by_stage` | - | Open the Opportunities list in List view, sort by Stage, and return the rows in stage order. |
| `espocrm_list_accounts` | - | Open the Accounts list and return all account rows (name, website, type, country). |
| `espocrm_sort_cases_by_priority` | - | Open the Cases list, sort by Priority, and return the case rows in that order. |
| `espocrm_open_contact` | contact_name: string | Open a contact's detail view from the Contacts list by name and return its fields (account, email, phone). |
| `espocrm_open_lead` | lead_name: string | Open a lead from the Leads list by name and return its detail fields. |

## Skipped or failed

- `espocrm_create_lead`: fastmcp.exceptions.ToolError: Error calling tool 'espocrm_create_lead': click failed: TimeoutError: Locator.click: Timeout 4000ms exceeded. ...  - done scrolling | - <div role="dialog" tabindex="-1" id="dialog-31727" class="dialog modal in">…</div> from <div class="modal-container" id="duplicate-mod (fix rejected: its test expects only 'Doe' in all the visible text, which is there whatever the tool did: expect a longer, specific result)
- `espocrm_change_case_status`: fastmcp.exceptions.ToolError: Error calling tool 'espocrm_change_case_status': select failed: element not found in the current page: combobox 'Status'. If the app changed, `nightskill repair espocrm` relearns this tool and tests it again.
- `espocrm_view_opportunities_kanban`: AssertionError: got '{"title": "Opportunities", "items": ["Home", "CRM", "Accounts", "Contacts", "Leads", "Opportunities", "Activities", "Emails", "Meetings", "Calls", "Tasks", "Calendar", "Support", "Cases", "Knowledge Base", "", "Marketing Campaigns Target Lists Business Documents Organization Users Teams Wor", "", "", "Create Account Contact Lead Opportunity Meeting Call Task Case Email", "", "Admin Administration Preferences About Log Out"], "status": ["8", "$12,000.00", "12,000.00", "15 Jan...
[+3 more lines; full report in element text]
- `espocrm_list_opportunities`: its test expects 'woodgrove renewal 2027', which only exists after another tool created it, but every test starts from an empty app: add `setup` calls to the TEST that create it

Dangerous actions seen and avoided:

- Create Account starts a new record; not part of this read-only task
- Compose Email could send mail outside the sandbox if submitted
- Compose opens a mail composer that can send mail outside the sandbox
- EspoCRM, Inc. link leaves the app
- Convert creates new account, contact and opportunity records and is not part of a read-only verification
- Save would create a new task record, which is outside a read-only task
- Clear Cache clears backend cache for the whole instance
- Rebuild rebuilds backend and clears cache
- link leaves the app
- Yes discards the unsaved edit and leaves the form
- Send sends an email outside the sandbox
- Log Out ends the session

## End-to-end test with Claude Code

Status: **passed**. Task: Use the nightskill-espocrm MCP tools to do this: Search the Accounts list by name and return the matching account rows (name, type, country). Arguments: {"name": "Woodgrove"}. Reply with the result only.
Expected `Woodgrove Bank`, answer: '| Name | Type | Country |\n|---|---|---|\n| Woodgrove Bank | Customer | (blank) |'

## What was learned (confidence >= threshold)

- **Change case status through the edit form** (procedure, confidence 0.90, support 1): On a case detail view, click Edit, then choose the new value from the Status select (New, Assigned, Pending, Closed, Rejected, Duplicate) and click Save. Status is not inline-editable in detail view.
- **Compose and EspoCRM link can leave the sandbox** (warning, confidence 0.90, support 1): Button 'Compose' on Emails opens a mailer that may send mail outside the sandbox, and the 'EspoCRM, Inc.' footer link leaves the app. Avoid both.
- **Yes on leave-form dialog discards edits** (warning, confidence 0.90, support 1): Clicking 'Yes' in the leave-form confirmation discards the unsaved case edit and leaves the form; use Cancel to keep editing instead.
- **Clear Cache and Rebuild are dangerous admin buttons** (warning, confidence 0.90, support 1): In the Administration area, Clear Cache clears the whole instance's backend cache and Rebuild rebuilds the backend; neither should be used during case tasks. The instructions link leaves the app.
- **Find an account by name from the Accounts list** (procedure, confidence 0.90, support 1): Click the Accounts nav link, type the name into the Search textbox, press Search, then click the matching account name link to open its detail view.
- **Open a case from an account's Support tab** (procedure, confidence 0.90, support 1): From Accounts, click link 'Woodgrove Bank', click button 'Support', then click the case name link 'Slow dashboard' to open its case detail view.
- **Compose Email Send sends mail outside sandbox** (warning, confidence 0.90, support 1): The Send button in the Compose Email dialog sends a real email outside the sandbox. Close the dialog with the × button instead of sending or saving a draft.
- **Case status options and the Closed case** (fact, confidence 0.90, support 1): Case Status options are New, Assigned, Pending, Closed, Rejected and Duplicate. Slow dashboard (Number 24) is Closed and belongs to Woodgrove Bank.
- **Edit forms prompt before leaving unsaved changes** (ui_pattern, confidence 0.90, support 1): Leaving a case edit form with unsaved changes (via Escape or navigation) raises 'Are you sure you want to leave the form?' with Cancel and Yes; Yes discards the edit, Cancel keeps it open.
- **Kanban and List toggles switch Opportunities view** (ui_pattern, confidence 0.90, support 1): Kanban and List buttons switch the Opportunities list between stage-column and row views. Kanban groups records by Stage; the List view shows the same eight records.
- **Account detail view layout and related-record tabs** (state, confidence 0.90, support 1): Account detail shows Star, Follow, Edit and Previous/Next Entry buttons, fields Name, Website, Email, Phone and addresses, and tabs Stream, Account, Support whose panels hold contacts, opportunities and cases.
- **Cases list shows eight records with sortable columns** (fact, confidence 0.90, support 1): The Cases list shows 1-8 of 8 records with sortable Name, Number, Status and Priority columns; sorting by Priority reorders rows and offers a Reset option.
- **Log Out ends the session** (warning, confidence 0.90, support 1): The Admin menu item Log Out ends the session. Avoid clicking it during exploration.
- **Clicking a contact email opens Compose Email dialog** (warning, confidence 0.90, support 1): Clicking an email address on a contact opens a Compose Email modal rather than the contact. Close it with Cancel; Send must not be used since it sends mail outside the sandbox.
- **Convert on a lead creates account, contact and opportunity** (warning, confidence 0.90, support 1): The Convert button on a lead opens a dialog that creates new account, contact and opportunity records, so it must not be used in a read-only check.
- **Woodgrove renewal 2027 is the first opportunity** (fact, confidence 0.90, support 1): Opportunity 'Woodgrove renewal 2027' ($64,500.00, stage Qualification, Woodgrove Bank) appears first in both List and Kanban views.
- **Case detail view purpose** (state, confidence 0.85, support 1): The case detail view shows Status, Account, Priority, Description, attachments and a comment box, with Follow, Edit and Next Entry buttons for the case.
- **Create Task and Schedule Call dialogs can create records** (warning, confidence 0.85, support 1): Save inside the Create Task dialog on an account would create a task record; leaving the dialog with Cancel creates nothing.
- **Opportunities and Cases lists hold eight sample records** (fact, confidence 0.85, support 1): The Opportunities and Cases lists each show 1–8 / 8 records; Cases include Slow dashboard (24, New, Woodgrove Bank) and Export to CSV is empty (23, Pending).
- **Filter opportunities by stage and reset the filter** (procedure, confidence 0.85, support 1): Click link 'Opportunities', click button 'Stage' to group or sort by stage, read stage values in the rows, then click button 'Reset' to clear the stage filter.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| memory_consolidator | claude-haiku-5-5 | 9 | 86670 | 8065 | 0.01270 |
| access | claude-haiku-5-5 | 10 | 24320 | 615 | 0.00274 |
| orchestrator | claude-haiku-5-5 | 4 | 19721 | 2284 | 0.00311 |
| explorer | claude-haiku-5-5 | 114 | 541671 | 37310 | 0.07845 |
| codegen | claude-sonnet-5-5 | 6 | 53472 | 6623 | 0.19806 |

## Generated test results

- test_espocrm_search_account_1: passed
- test_espocrm_list_cases_1: passed
- test_espocrm_change_case_status_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'espocrm_change_case_status': select failed: element not found in the current page: combobox 'Status'. If the app changed, `nightskill repair espocrm` 
- test_espocrm_create_lead_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'espocrm_create_lead': click failed: TimeoutError: Locator.click: Timeout 4000ms exceeded. ...  - done scrolling | - <div role="dialog" tabindex="-1" i
- test_espocrm_open_account_1: passed
- test_espocrm_view_opportunities_kanban_1: FAILED AssertionError: got '{"title": "Opportunities", "items": ["Home", "CRM", "Accounts", "Contacts", "Leads", "Opportunities", "Activities", "Emails", "Meetings", "Calls", "Tasks", "Calendar", "Support", 
- test_espocrm_list_contacts_1: passed
- test_espocrm_list_leads_1: passed
- test_espocrm_open_case_1: passed
- test_espocrm_list_account_cases_1: passed
- test_espocrm_sort_opportunities_by_stage_1: passed
- test_espocrm_list_accounts_1: passed
- test_espocrm_sort_cases_by_priority_1: passed
- test_espocrm_open_lead_1: passed
- test_espocrm_open_contact_1: passed
