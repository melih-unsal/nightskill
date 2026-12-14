# nightskill report: Tasks (TodoMVC style web app)

- Run: `todo-12141635-e5ff`  
- Generated: 2026-12-14T16:41:05+00:00  
- Run cost: $0.0671 (budget $0.40)  
- App graph: 4 screens, 34 actions tried, 1 dangerous actions avoided  
- Not explored yet: 0 menus, tabs and buttons

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `todo_add` | title: string | Add a new task to the todo list by its title. Returns the visible text of the list after adding, including the new task and the items counter. |
| `todo_mark_done` | title: string | Mark an existing task as done by its title. Returns the visible text afterwards, including the updated items left counter. |
| `todo_delete` | title: string | Delete one task by its title using its row delete button. Returns the visible text of the remaining list. |
| `todo_show_active` | - | Show only the active (not completed) tasks and return their visible text with the items counter. |
| `todo_list` | - | List all tasks currently in the todo app (All view) and the remaining-items counter. Returns the visible text of the task list. |
| `todo_show_completed` | - | Show only completed tasks (Completed filter) and return the visible text of that view. |

## Skipped or failed

- `todo_add_and_mark_done`: its test acts on an existing item (a control named after a parameter) but every test starts from an empty app: keep the tool's steps as they are and add `setup` calls to the TEST that create the item with another tool (never add creating steps to the tool itself)

Dangerous actions seen and avoided:

- Clear completed removes tasks in bulk; not allowed for this objective

## End-to-end test with Claude Code

Status: **passed**. Task: Use the nightskill-todo MCP tools to do this: Add a new task to the todo list by its title. Returns the visible text of the list after adding, including the new task and the items counter. Arguments: {"title": "Test task 1"}. Reply with the result only.
Expected `Test task 1`, answer: 'Tasks | Test task 1 × | Test task 1 | 1 item left'

## What was learned (confidence >= threshold)

- **Add a task by typing and pressing Return** (procedure, confidence 0.95, support 1): Type the task title into textbox 'New task title', then press Return. The task appears as a listitem with its own checkbox and delete button, and the counter updates.
- **Delete a single task with its delete button** (procedure, confidence 0.95, support 1): Click button 'Delete <title>' on the task's row. The row, its checkbox, and its delete button disappear immediately with no confirmation, and the counter updates.
- **Mark a task done with its checkbox** (procedure, confidence 0.90, support 1): Click checkbox 'Mark <title> as done'. The counter drops by one, for example from '1 item left' to '0 items left', and the task moves out of the Active view.
- **Empty list shows placeholder text** (fact, confidence 0.90, support 1): When no tasks exist, the list shows 'Nothing to do yet.' and the footer counter reads '0 items left'.
- **Filter links switch the task view** (ui_pattern, confidence 0.85, support 1): Links 'All', 'Active' and 'Completed' each navigate to the same screen and change which tasks are listed. The URL hash changes to #/, #/active or #/completed.
- **Bulk clear buttons are destructive** (warning, confidence 0.85, support 1): Buttons 'Delete all' and 'Clear completed' remove tasks in bulk. They are not allowed for single-task objectives and should not be used casually.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| access | claude-haiku-5-5 | 6 | 13800 | 399 | 0.00158 |
| codegen | claude-sonnet-5-5 | 4 | 10304 | 2810 | 0.05133 |
| explorer | claude-haiku-5-5 | 22 | 57313 | 8703 | 0.01065 |
| memory_consolidator | claude-haiku-5-5 | 2 | 10881 | 1636 | 0.00191 |
| orchestrator | claude-haiku-5-5 | 3 | 9546 | 1333 | 0.00162 |

## Generated test results

- test_todo_add_1: passed
- test_todo_list_1: passed
- test_todo_mark_done_1: passed
- test_todo_delete_1: passed
- test_todo_show_active_1: passed
- test_todo_show_completed_1: passed
