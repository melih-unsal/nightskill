# nightskill report: HomeBank

- Run: `homebank-12142221-fa80`  
- Generated: 2026-12-14T22:40:53+00:00  
- Last verified: 2026-12-24 (14 of 14 tools passed their tests)  
- Run cost: $0.2264 (budget $0.45)  
- App graph: 50 screens, 165 actions tried, 2 dangerous actions avoided  
- Not explored yet: 0 menus, tabs and buttons

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `homebank_list_payees` | - | List the payees known in HomeBank by opening the Manage Payees screen. Returns the payee names. |
| `homebank_list_categories` | - | List the categories and subcategories of HomeBank by opening the Manage Categories screen. Returns the category names. |
| `homebank_list_all_transactions` | - | List transactions of all accounts via Transactions > Show all... Returns the rows of the transaction table. |
| `homebank_list_currencies` | - | List the currencies and exchange rates defined in HomeBank (Manage > Currencies). Returns the rows of the currencies table. |
| `homebank_list_assignments` | - | List the keyword-to-payee assignment rules (Manage > Assignments). Returns the rules table rows. |
| `homebank_list_scheduled_transactions` | - | List the scheduled recurring transactions (Manage > Scheduled/Template). Returns the table rows. |
| `homebank_list_tags` | - | List the tags defined in HomeBank (Manage > Tags). Returns the tag names. |
| `homebank_read_budget` | - | Read the monthly budget table per category (Manage > Budget (table view)). Returns the table rows. |
| `homebank_read_statistics_report` | - | Open the Statistics Report from the Reports menu and return its fields (date range, period, totals for expense, income and total). Closes the report afterwards. |
| `homebank_read_trend_time_report` | - | Open the Trend Time report from the Reports menu and return its fields (date range, interval and options). Closes it afterwards. |
| `homebank_read_budget_manage` | - | Open Manage Budget from Manage > Budget... and return the category budget rows (Expense/Income categories). Closes it afterwards. |
| `homebank_read_balance_report` | - | Open the Balance report and return its visible content. |

## Skipped or failed

- `homebank_add_transaction`: AssertionError: got 'Your accounts | Total chart | Time chart | Scheduled | Future | Remind'
assert False
 +  where False = check('Your accounts | Total chart | Time chart | Scheduled | Future | Remind', 'HomeBank', None)
 +    where 'Your accounts | Total chart | Time chart | Scheduled | Future | R (fix rejected: its test expects only '12' in all the visible text, which is there whatever the tool did: expect a longer, specific result)
- `homebank_list_accounts`: AssertionError: inconclusive: the tool read '["", "", "", "(no type)", "", "", "", "", "", "", "Paypal Account", "$ 500,00", "$ 500,00", "$ 500,00", "", "", "", "Bitcoin Account", "0.42 BTC", "0.42 BTC", "0.42 BTC", "", "", "", "Total", "10\u202f462,71", "10\u202f462,71", "10\u202f462,71", "", "", "", "Bank", "", "", "", "", "", "", "Cheque account", "66,93", "-154,53", "513,10", "", "", "", "Checking", "", "", "", "", "", "", "Japan account", "¥ 560", "¥ 565", "¥ 565", "", "", "", "Total", "4,0...
[+7 more lines; full report in element text]
- `homebank_list_account_transactions`: AssertionError: got '["", "", "", "(no type)", "", "", "", "", "", "", "Paypal Account", "$ 500,00", "$ 500,00", "$ 500,00", "", "", "", "Bitcoin Account", "0.42 BTC", "0.42 BTC", "0.42 BTC", "", "", "", "Total", "10\u202f462,71", "10\u202f462,71", "10\u202f462,71", "", "", "", "Bank", "", "", "", "", "", "", "Cheque account", "66,93", "-154,53", "513,10", "", "", "", "Checking", "", "", "", "", "", "", "Japan account", "¥ 560", "¥ 565", "¥ 565", "", "", "", "Total", "4,00", "4,00", "4,00", "", ...
[+3 more lines; full report in element text]

Dangerous actions seen and avoided:

- Donate opens an external page outside the sandbox

## End-to-end test with Claude Code

Status: **passed**. Task: Use the nightskill-homebank MCP tools to do this: List the payees known in HomeBank by opening the Manage Payees screen. Returns the payee names. Arguments: {}. Reply with the result only.
Expected `Allianz`, answer: 'Payees (13): Allianz, Corner Pharma, Dr Joyeux, EDF, Free Telecom, GRDF, Laforêt, Leclerc drive, Me, Netflix, Peugeot 106, Prixtel, Total Access\n\nThe raw output also included account balances and transaction rows, which I left out.'

## What was learned (confidence >= threshold)

- **Remove in Manage Assignments permanently deletes rules** (warning, confidence 0.92, support 1): Clicking Remove in Manage Assignments opens a Warning; Delete permanently removes the assignment and marks the file modified. Cancel keeps it unchanged.
- **Open Manage Categories from the Category button** (procedure, confidence 0.90, support 1): Click the push button 'Category' on the main toolbar to open the 'Manage Categories' screen listing categories and subcategories. Press Escape to return to the main window.
- **Main window lists accounts with balances and total** (fact, confidence 0.90, support 1): The main household.xhb window shows account rows (Paypal Account, Bitcoin Account, Cheque account, Checking, Japan account) with a Total of 10 462,71 € and Account, Payee and Category buttons.
- **Open Add transaction from Transactions menu** (procedure, confidence 0.90, support 1): Click the Transactions menu on the main window, then click menu item 'Add...' to open the 'Add transaction' dialog with Expense, Income, Transfer radios and Date, Amount, Account fields.
- **Post scheduled writes transactions to the file** (warning, confidence 0.90, support 1): Transactions > Post scheduled creates scheduled transactions in the data (reported 'transaction added: 664'). Avoid it when working with dummy data, since it alters the file.
- **Open All transactions list** (procedure, confidence 0.90, support 1): Click the Transactions menu and then menu item 'Show all...' to open 'All transactions - HomeBank', which lists rows with dates, amounts and payees.
- **Manage Payees screen lists payees with Add toggle** (state, confidence 0.90, support 1): Manage Payees is a separate window opened by the Payee button, showing a table of payees with an Add toggle button. Escape returns to the main window.
- **Never use Save; it writes the sample file** (warning, confidence 0.90, support 1): Save writes household.xhb to disk and is not needed for exploration. Avoid it once the title shows the unsaved '*' marker.
- **Open Statistics report from the main window** (procedure, confidence 0.90, support 1): Click push button 'Statistics' in the main window to open 'Statistics Report' with To/From date fields, a period combo defaulting to 'This Quarter', and Total/Time/List/Column radios.
- **Open and close Manage Payees** (procedure, confidence 0.90, support 1): From the main HomeBank window, click push button 'Payee' to open Manage Payees, then press Escape to close it and return to the main window without changes.
- **Open and cancel the Add transaction dialog safely** (procedure, confidence 0.90, support 1): Click menu 'Transactions', then menu item 'Add...' (or toolbar 'Add'), then press Escape to close without saving.
- **Manage menu lists all management screens** (fact, confidence 0.90, support 1): The Manage menu lists Wallet, Accounts, Payees, Categories, Scheduled/Template, Budget, Budget (table view), Assignments, Currencies and Tags submenu items.
- **Open Manage Tags screen from Manage menu** (procedure, confidence 0.90, support 1): Click menu 'Manage', then click menu item 'Tags...' to open the Manage Tags screen showing '(no tag)', toggle button 'Add' and push button 'Close'. Press Escape to return to the main window.
- **Manage Assignments lists keyword-to-payee rules** (state, confidence 0.90, support 1): Manage Assignments shows a Search field and a table of assignment rules (keyword, target payee and category), with Remove and Close buttons.
- **Statistics Report shows totals for a date range** (state, confidence 0.88, support 1): The Statistics Report has To/From dates, a Range combo (default This Quarter), a Type filter, View by and Mode options, and Expense, Income and Total summaries.
- **Open an account's transaction list by double-clicking** (procedure, confidence 0.85, support 1): Double-click the account row 'Japan account' in the main window to open 'Japan account - HomeBank' with Status, Type and Range filters and balance summaries.
- **Japan account balance and transaction range** (fact, confidence 0.85, support 1): The main window shows the Japan account balance as ¥ 565; its transaction window shows 0 transactions for 10/01/26 to 12/31/26 with cleared ¥ 560.
- **Donate button opens an external page** (warning, confidence 0.85, support 1): The push button 'Donate' on the main window opens an external web page outside the app sandbox; do not click it.
- **Never use Post scheduled** (warning, confidence 0.85, support 1): The Transactions menu contains 'Post scheduled', which writes scheduled transactions into the file. The task should avoid it; use Add... or Show... instead.
- **Japan account window lists transactions with filters** (state, confidence 0.85, support 1): The Japan account window shows Status, Type and Range filters, a Search field, and a balance summary. In range 10/01/26 to 12/31/26 it lists 0 transactions with Today 565 and Cleared 560.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| orchestrator | claude-haiku-5-5 | 8 | 41444 | 4283 | 0.00629 |
| explorer | claude-haiku-5-5 | 106 | 391783 | 34293 | 0.06087 |
| codegen | claude-sonnet-5-5 | 6 | 39735 | 5100 | 0.14852 |
| memory_consolidator | claude-haiku-5-5 | 8 | 65772 | 8376 | 0.01077 |

## Generated test results

- test_homebank_list_accounts_1: FAILED AssertionError: inconclusive: the tool read '["", "", "", "(no type)", "", "", "", "", "", "", "Paypal Account", "$ 500,00", "$ 500,00", "$ 500,00", "", "", "", "Bitcoin Account", "0.42 BTC", "0.42 BT
- test_homebank_list_payees_1: passed
- test_homebank_list_categories_1: passed
- test_homebank_list_account_transactions_1: FAILED AssertionError: got '["", "", "", "(no type)", "", "", "", "", "", "", "Paypal Account", "$ 500,00", "$ 500,00", "$ 500,00", "", "", "", "Bitcoin Account", "0.42 BTC", "0.42 BTC", "0.42 BTC", "", "", 
- test_homebank_list_all_transactions_1: passed
- test_homebank_add_transaction_1: FAILED AssertionError: got 'Your accounts | Total chart | Time chart | Scheduled | Future | Remind'
assert False
 +  where False = check('Your accounts | Total chart | Time chart | Scheduled | Future | Remin
- test_homebank_list_currencies_1: passed
- test_homebank_list_assignments_1: passed
- test_homebank_list_scheduled_transactions_1: passed
- test_homebank_list_tags_1: passed
- test_homebank_read_budget_1: passed
- test_homebank_read_statistics_report_1: passed
- test_homebank_read_trend_time_report_1: passed
- test_homebank_read_balance_report_1: passed
- test_homebank_read_budget_manage_1: passed

## Combined in the hub (2026-12-24)

Run `homebank-12142221-fa80`: 2 new (homebank_add_transaction, homebank_spending_per_category); 12 already in the hub (homebank_list_payees, homebank_list_categories, homebank_list_all_transactions, homebank_list_currencies, homebank_list_assignments, homebank_list_scheduled_transactions, homebank_list_tags, homebank_read_budget, homebank_read_statistics_report, homebank_read_trend_time_report, homebank_read_budget_manage, homebank_read_balance_report). The hub now has 14 verified tools.
