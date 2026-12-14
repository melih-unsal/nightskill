---
name: todo-list
description: List all tasks currently in the todo app (All view) and the remaining-items counter. Returns the visible text of the task list. Works on Tasks (TodoMVC style web app); returns Visible text of the All view: task titles and the 'N items left' counter.
---

# Todo List

List all tasks currently in the todo app (All view) and the remaining-items counter. Returns the visible text of the task list.

Learned automatically by nightskill from Tasks (TodoMVC style web app) (run `todo-12141635-e5ff`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `todo_list` on the `nightskill-todo` MCP server
(no arguments).
It returns: Visible text of the All view: task titles and the 'N items left' counter

## Steps (what the tool does in the app)

1. Click link 'All'
2. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#736, L2#759, L2#761.
- Warning: DANGEROUS, not performed: Clear completed removes tasks in bulk; not allowed for this objective
