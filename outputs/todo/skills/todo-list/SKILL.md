---
name: todo-list
description: Use to list the tasks currently shown in the Tasks screen. Returns all visible task row names; use it to check the current state of the list. Works on Tasks (TodoMVC style web app); returns Names of all visible task list items, each shown as 'title ×', separated by ' | '.
---

# Todo List

Use to list the tasks currently shown in the Tasks screen. Returns all visible task row names; use it to check the current state of the list.

Learned automatically by nightskill from Tasks (TodoMVC style web app) (run `todo-12101507-0b83`, 2026-12-10).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `todo_list` on the `nightskill-todo` MCP server
(no arguments).
It returns: Names of all visible task list items, each shown as 'title ×', separated by ' | '.

## Steps (what the tool does in the app)

1. Read the result (items)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#160, L2#164, L2#171.
- Warning: DANGEROUS, not performed: Delete all removes every task; must not be pressed
- Warning: DANGEROUS, not performed: Clear completed permanently removes completed tasks
- Warning: DANGEROUS, not performed: Delete all removes every task
