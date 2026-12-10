---
name: todo-list
description: List the tasks currently shown on the Tasks screen (All view). Use to read which task titles exist. Returns the visible task rows as text. Works on Tasks (TodoMVC style web app); returns Names of the task rows on the All view, one per task, each shown as 'title ×'.
---

# Todo List

List the tasks currently shown on the Tasks screen (All view). Use to read which task titles exist. Returns the visible task rows as text.

Learned automatically by nightskill from Tasks (TodoMVC style web app) (run `todo-12101528-4483`, 2026-12-10).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `todo_list` on the `nightskill-todo` MCP server
(no arguments).
It returns: Names of the task rows on the All view, one per task, each shown as 'title ×'.

## Steps (what the tool does in the app)

1. Click link 'All'
2. Read the result (items)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#222, L2#225, L2#205, L2#211, L2#173, L2#154.
- Warning: DANGEROUS, not performed: Delete all removes every task; must not be pressed
- Warning: DANGEROUS, not performed: Clear completed permanently removes completed tasks
- Warning: DANGEROUS, not performed: Delete all removes every task
