---
name: todo-show-completed
description: Show only the completed tasks (Completed filter) and return them as items. Works on Tasks (TodoMVC style web app); returns names of the completed tasks in the Completed view.
---

# Todo Show Completed

Show only the completed tasks (Completed filter) and return them as items.

Learned automatically by nightskill from Tasks (TodoMVC style web app) (run `todo-12141635-e5ff`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `todo_show_completed` on the `nightskill-todo` MCP server
(no arguments).
It returns: names of the completed tasks in the Completed view

## Steps (what the tool does in the app)

1. Click link 'Completed'
2. Read the result (items)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#736, L2#759, L2#758.
- Warning: DANGEROUS, not performed: Clear completed removes tasks in bulk; not allowed for this objective
