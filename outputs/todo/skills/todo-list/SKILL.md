---
name: todo-list
description: List the tasks currently shown in the todo app under the All filter. Returns the task rows as items. Works on Tasks (TodoMVC style web app); returns names of the tasks listed in the All view.
---

# Todo List

List the tasks currently shown in the todo app under the All filter. Returns the task rows as items.

Learned automatically by nightskill from Tasks (TodoMVC style web app) (run `todo-12141635-e5ff`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `todo_list` on the `nightskill-todo` MCP server
(no arguments).
It returns: names of the tasks listed in the All view

## Steps (what the tool does in the app)

1. Click link 'All'
2. Read the result (items)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#736, L2#759, L2#756.
- Warning: DANGEROUS, not performed: Clear completed removes tasks in bulk; not allowed for this objective
