---
name: regex101-substitute
description: Use to replace regex matches in a text with a replacement on the Substitution tab. Type pattern, test string and replacement, then read the substitution result. Returns the resulting text. Works on regex101: Online Regex Tester, Builder, Converter & Debugger; returns The substitution result text with replacements applied.
---

# Regex101 Substitute

Use to replace regex matches in a text with a replacement on the Substitution tab. Type pattern, test string and replacement, then read the substitution result. Returns the resulting text.

Learned automatically by nightskill from regex101: Online Regex Tester, Builder, Converter & Debugger (run `regex101-12112203-4f63`, 2026-12-11).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `regex101_substitute` on the `nightskill-regex101` MCP server
(`pattern`: regular expression to match; `test_string`: text to replace in; `replacement`: replacement text).
It returns: The substitution result text with replacements applied.

## Steps (what the tool does in the app)

1. Click link 'Substitution'
2. Type `{test_string}` into textbox 'Test String' (replacing its content)
3. Type `{pattern}` into textbox 'Regular expression' (replacing its content)
4. Type `{replacement}` into textbox 'Replacement' (replacing its content)
5. Wait 1.0 s
6. Read the result (element of textbox 'Substitution result')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#1363, L2#1367, L2#1366, L2#1354.
- Warning: DANGEROUS, not performed: Save & Share publishes the regex externally, forbidden by the objective
- Warning: DANGEROUS, not performed: Upgrade to Pro leads to a purchase flow
- Warning: DANGEROUS, not performed: Get Regex101 Pro leads to a purchase flow
