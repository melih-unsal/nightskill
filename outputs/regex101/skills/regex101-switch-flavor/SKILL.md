---
name: regex101-switch-flavor
description: Use to switch the regex engine flavor (e.g. JavaScript, Python, Golang, Java, Rust, POSIX ERE) on the main editor. Returns the flavor button label confirming the choice. Works on regex101: Online Regex Tester, Builder, Converter & Debugger; returns Visible text including the new flavor label, e.g. 'Flavor: JavaScript'.
---

# Regex101 Switch Flavor

Use to switch the regex engine flavor (e.g. JavaScript, Python, Golang, Java, Rust, POSIX ERE) on the main editor. Returns the flavor button label confirming the choice.

Learned automatically by nightskill from regex101: Online Regex Tester, Builder, Converter & Debugger (run `regex101-12112203-4f63`, 2026-12-11).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `regex101_switch_flavor` on the `nightskill-regex101` MCP server
(`flavor`: flavor label, e.g. JavaScript).
It returns: Visible text including the new flavor label, e.g. 'Flavor: JavaScript'.

## Steps (what the tool does in the app)

1. Click button 'Flavor: PCRE2 (PHP)'
2. Click button '{flavor}'
3. Wait 1.0 s
4. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#1355, L2#1393, L2#1398, L2#1360.
- Warning: DANGEROUS, not performed: Save & Share publishes the regex externally, forbidden by the objective
- Warning: DANGEROUS, not performed: Upgrade to Pro leads to a purchase flow
- Warning: DANGEROUS, not performed: Get Regex101 Pro leads to a purchase flow
