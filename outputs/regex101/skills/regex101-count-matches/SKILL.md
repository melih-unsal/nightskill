---
name: regex101-count-matches
description: Use to count regex matches in a test string on the main regex101 editor. Type the pattern and the test string, then read the match count shown in the results button. Returns the match count text (e.g. '2 matches'). Works on regex101: Online Regex Tester, Builder, Converter & Debugger; returns Visible text containing the match count, e.g. '2 matches'.
---

# Regex101 Count Matches

Use to count regex matches in a test string on the main regex101 editor. Type the pattern and the test string, then read the match count shown in the results button. Returns the match count text (e.g. '2 matches').

Learned automatically by nightskill from regex101: Online Regex Tester, Builder, Converter & Debugger (run `regex101-12112203-4f63`, 2026-12-11).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `regex101_count_matches` on the `nightskill-regex101` MCP server
(`pattern`: regular expression to match; `test_string`: text to search in).
It returns: Visible text containing the match count, e.g. '2 matches'.

## Steps (what the tool does in the app)

1. Click textbox 'Regular expression'
2. Type `{pattern}` into textbox 'Regular expression' (replacing its content)
3. Click textbox 'Test String'
4. Type `{test_string}` into textbox 'Test String' (replacing its content)
5. Wait 1.0 s
6. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#1354, L2#1353, L2#1433, L2#1395.
- Warning: DANGEROUS, not performed: Save & Share publishes the regex externally, forbidden by the objective
- Warning: DANGEROUS, not performed: Upgrade to Pro leads to a purchase flow
- Warning: DANGEROUS, not performed: Get Regex101 Pro leads to a purchase flow
