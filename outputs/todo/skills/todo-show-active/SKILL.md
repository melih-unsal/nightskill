---
name: todo-show-active
description: Switch to the Active view and return the tasks that are not yet done, with the items-left counter. Works on Tasks (TodoMVC style web app); returns Visible text of the Active view.
---

# Todo Show Active

Switch to the Active view and return the tasks that are not yet done, with the items-left counter.

Learned automatically by nightskill from Tasks (TodoMVC style web app) (run `todo-12141635-e5ff`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `todo_show_active` on the `nightskill-todo` MCP server
(no arguments).
It returns: Visible text of the Active view

## Steps (what the tool does in the app)

1. Click link 'Active'
2. Read the result (page)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#736, L2#759.
- Warning: DANGEROUS, not performed: Clear completed removes tasks in bulk; not allowed for this objective
