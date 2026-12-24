---
name: homebank-add-transaction
description: Adds an expense transaction with a date, amount, payee, category and memo to a chosen account in HomeBank, and returns to the account list with the new row shown. Works on HomeBank; returns what the app shows after the last step.
---

# Homebank Add Transaction

Adds an expense transaction with a date, amount, payee, category and memo to a chosen account in HomeBank, and returns to the account list with the new row shown.

An agent did this task once in HomeBank, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `homebank_add_transaction` on the `nightskill-homebank` MCP server
(`account`: the account to add the transaction to (for example Cheque account); `date`: the transaction date in month/day/year (for example 11/03/26); `amount`: the amount, negative for an expense (for example -12.50); `payee`: the payee name (for example Bakery); `category`: the category to type in (for example Food); `memo`: the memo text (for example Bread rolls)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Double click table cell '{account}': open the account window to add a transaction in it
2. Click push button 'Add': open the Add transaction dialog
3. Type `{date}` into text 'Date' (replacing its content): set the transaction date
4. Type `{amount}` into spin button 'Amount' (replacing its content): enter the amount
5. Type `{payee}` into text 'Payee' (replacing its content): enter the payee
6. Type `{category}` into text 'Category' (replacing its content): set the category
7. Type `{memo}` into text 'Memo' (replacing its content): fill in the memo
8. Click push button 'Add': add the transaction with the Add button
9. Read the result (fields)
10. Click push button 'Close': leave the app as it was

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
