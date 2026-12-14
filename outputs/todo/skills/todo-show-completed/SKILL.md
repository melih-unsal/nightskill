---
name: todo-show-completed
description: Show only completed tasks (Completed filter) and return the visible text of that view. Works on Tasks (TodoMVC style web app); returns Visible text of the Completed view: only finished task titles and the counter.
---

# Todo Show Completed

Show only completed tasks (Completed filter) and return the visible text of that view.

Learned automatically by nightskill from Tasks (TodoMVC style web app) (run `todo-12141635-e5ff`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `todo_show_completed` on the `nightskill-todo` MCP server
(no arguments).
It returns: Visible text of the Completed view: only finished task titles and the counter

## Steps (what the tool does in the app)

1. Click link 'Completed'
2. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#736, L2#759.
- Warning: DANGEROUS, not performed: Clear completed removes tasks in bulk; not allowed for this objective
