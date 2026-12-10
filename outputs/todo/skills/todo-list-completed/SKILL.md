---
name: todo-list-completed
description: Use to list the tasks that are done by switching to the Completed filter and reading the task rows. Use it to verify that a task was marked done. Returns the names of completed task rows. Works on Tasks (TodoMVC style web app); returns Names of task rows on the Completed view, formatted as '<title> ×'. Empty when no task is done.
---

# Todo List Completed

Use to list the tasks that are done by switching to the Completed filter and reading the task rows. Use it to verify that a task was marked done. Returns the names of completed task rows.

Learned automatically by nightskill from Tasks (TodoMVC style web app) (run `todo-12101528-4483`, 2026-12-10).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `todo_list_completed` on the `nightskill-todo` MCP server
(no arguments).
It returns: Names of task rows on the Completed view, formatted as '<title> ×'. Empty when no task is done.

## Steps (what the tool does in the app)

1. Click link 'Completed'
2. Wait 0.5 s
3. Read the result (items)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#202, L2#221, L2#200, L2#201.
- Warning: DANGEROUS, not performed: Delete all removes every task; must not be pressed
- Warning: DANGEROUS, not performed: Clear completed permanently removes completed tasks
- Warning: DANGEROUS, not performed: Delete all removes every task
