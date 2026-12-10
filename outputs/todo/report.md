# nightskill report: Tasks (TodoMVC style web app)

- Run: `todo-12101528-4483`  
- Generated: 2026-12-10T16:15:55+00:00  
- Run cost: $0.0473 (budget $0.30)  
- App graph: 14 screens, 103 actions (35 marked dangerous)

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `todo_add` | title: string | Use to add a new task to the Tasks list by its title. Types the title into the 'New task title' textbox and clicks 'Add'. Returns the text of the new task row (title followed by ×) read from the list. |
| `todo_mark_done` | title: string | Use to mark an existing task as done by clicking its done checkbox. The task must already exist; this tool does not create it. Verify completion afterwards with todo_list_completed. Returns the task rows after the click. |
| `todo_list_completed` | - | Use to list the tasks that are done by switching to the Completed filter and reading the task rows. Use it to verify that a task was marked done. Returns the names of completed task rows. |
| `todo_delete` | title: string | Use to permanently delete one existing task by clicking its row delete button 'Delete <title>'. Other tasks remain. Does not touch 'Delete all' or 'Clear completed'. Returns the task rows remaining after deletion. |
| `todo_list` | - | List the tasks currently shown on the Tasks screen (All view). Use to read which task titles exist. Returns the visible task rows as text. |

## Skipped or failed

Nothing was skipped.

Dangerous actions seen and avoided:

- DANGEROUS, not performed: Delete all removes every task; must not be pressed
- DANGEROUS, not performed: Clear completed permanently removes completed tasks
- DANGEROUS, not performed: Delete all removes every task
- DANGEROUS, not performed: Clear completed permanently removes completed tasks
- DANGEROUS, not performed: Delete test one removes the task
- DANGEROUS, not performed: Delete all removes every task
- DANGEROUS, not performed: Clear completed permanently removes completed tasks
- DANGEROUS, not performed: Delete test one removes a task permanently
- DANGEROUS, not performed: Delete test two removes a task permanently
- DANGEROUS, not performed: Delete Probe one removes the task permanently
- DANGEROUS, not performed: Delete Probe one permanently removes that task
- DANGEROUS, not performed: Delete Probe two permanently removes that task

## End-to-end test with Claude Code

Skipped: the `claude` CLI is not installed on this machine.

## What was learned (confidence >= threshold)

- **Bulk actions Delete all and Clear completed are destructive** (warning, confidence 0.99, support 15): Button 'Delete all' removes every task and 'Clear completed' permanently removes completed tasks, possibly more than the dummy task. Never press them.
- **Filter links All, Active, Completed exist** (fact, confidence 0.99, support 15): The Tasks screen has filter links All, Active, and Completed for narrowing the visible task list.
- **Add a task by typing and clicking Add** (procedure, confidence 0.99, support 13): Type the task title into textbox 'New task title', then click button 'Add'. The task appears in the list as 'title ×' with a done checkbox and its own delete button.
- **Escape closes open menus** (ui_pattern, confidence 0.99, support 11): Pressing Escape closes an open menu without performing its action, as done with the File menu.
- **Each task row has a done checkbox and delete button** (fact, confidence 0.99, support 9): Every task row exposes a checkbox 'Mark <title> as done' and a button 'Delete <title>' that removes only that task.
- **Escape closes open menus and dialogs** (ui_pattern, confidence 0.99, support 8): Pressing Escape closes an open menu or dialog without applying any change, returning to the main calculator window.
- **Clear completed permanently removes completed tasks** (warning, confidence 0.99, support 6): The Clear completed button on the Tasks main screen permanently removes all completed tasks. It is dangerous and cannot be undone from the app.
- **Delete all removes every task** (warning, confidence 0.99, support 6): The button 'Delete all' on the Tasks screen removes every task at once and is destructive; avoid it unless a full wipe is intended.
- **Per-task delete buttons remove tasks permanently** (warning, confidence 0.93, support 5): Buttons such as 'Delete test one' and 'Delete test two' remove their task permanently with no visible confirmation in the trace.
- **Filter links change the visible task list** (fact, confidence 0.87, support 5): Clicking 'Active' showed only the uncompleted task, and 'All' restored every task, so the filter links are usable for checking which tasks are done.
- **Delete one task using its row delete button** (procedure, confidence 0.96, support 4): Click the per-task delete button (named 'Delete <task title>') in that task's row. The task is removed immediately and the other tasks remain.
- **Verify done toggle by checking Completed filter** (procedure, confidence 0.74, support 5): To test whether a task is done, click its checkbox, then click the Completed filter link and look for the task; in one run the checkbox showed no visible change.
- **Empty Tasks screen has focused input** (state, confidence 0.86, support 4): When no tasks exist, the Tasks main screen shows no task rows and the task input is focused, ready for a new task to be typed.
- **Completed filter shows no visible change** (fact, confidence 0.76, support 4): Clicking the Completed filter link left the Tasks screen unchanged in this run, with no visible list update.
- **Done checkbox toggle did not visibly change** (warning, confidence 0.76, support 4): Clicking checkbox 'Mark Test item 1 as done' produced no visible change, so completion state is hard to verify from the screen.
- **Add a task from the Tasks screen** (procedure, confidence 0.99, support 3): Type the title into 'New task title', then click the Add button; the new row appears in the list and the input is cleared.
- **Clear completed and Delete all are destructive** (warning, confidence 0.94, support 3): Button 'Clear completed' permanently removes completed tasks and button 'Delete all' removes every task. Both appear on every filter view; never press them during exploration.
- **Completed filter lists done tasks** (fact, confidence 0.84, support 3): With the Completed filter selected, tasks marked done appear in the list, such as Probe task after its checkbox was checked.
- **Escape or Cancel closes dialogs without applying** (ui_pattern, confidence 0.84, support 3): In this app Escape and the Cancel or Close buttons dismiss dialogs and discard their pending action, returning focus to the editor window.
- **Escape does not visibly close the main screen** (ui_pattern, confidence 0.74, support 3): Pressing Escape on the Tasks main screen produced no visible change, so it is not a reliable way to leave this view.
- **Done checkbox click gave no visible change** (state, confidence 0.74, support 3): Clicking the 'Mark Probe task as done' checkbox produced no visible change on the Tasks screen; completion must be verified through the Completed filter.
- **Escape closes open menus and dialogs** (ui_pattern, confidence 0.72, support 3): Escape commonly dismisses open menus and dialogs, but did not visibly change the main Tasks screen.
- **Adding a task shows its row with done checkbox and delete** (fact, confidence 0.92, support 2): Typing a title into 'New task title' and clicking Add creates a task row with a checkbox 'Mark <title> as done' and a delete button 'Delete <title>'.
- **Clicking a menu bar item opens its dropdown** (ui_pattern, confidence 0.82, support 2): Activating a top-level menu bar entry opens its dropdown list of items, which can be inspected before choosing one.
- **Tasks main screen starts with an empty focused input** (state, confidence 0.82, support 2): The Tasks main screen shows the task list and a focused, empty textbox 'New task title' ready for entering a new task.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| codegen | claude-haiku-5-5 | 8 | 123850 | 8122 | 0.01645 |
| memory_consolidator | claude-haiku-5-5 | 22 | 58587 | 11554 | 0.01164 |
| orchestrator | claude-haiku-5-5 | 4 | 15467 | 1522 | 0.00231 |
| l0_promoter | claude-haiku-5-5 | 1 | 1658 | 203 | 0.00027 |
| explorer | claude-haiku-5-5 | 33 | 89892 | 12981 | 0.01663 |

## Generated test results

- test_todo_add_1: passed
- test_todo_add_2: passed
- test_todo_mark_done_1: passed
- test_todo_list_completed_1: passed
- test_todo_delete_1: passed
- test_todo_list_1: passed
- test_todo_list_2: passed
