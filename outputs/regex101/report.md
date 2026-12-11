# nightskill report: regex101: Online Regex Tester, Builder, Converter & Debugger

- Run: `regex101-12112203-4f63`  
- Generated: 2026-12-11T22:26:44+00:00  
- Run cost: $0.2272 (budget $0.25)  
- App graph: 94 screens, 482 actions tried, 205 dangerous actions avoided  
- Not explored yet: 1 menus, tabs and buttons (button 'ASCII digit escapes aD')

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `regex101_count_matches` | pattern: string, test_string: string | Use to count regex matches in a test string on the main regex101 editor. Type the pattern and the test string, then read the match count shown in the results button. Returns the match count text (e.g. '2 matches'). |
| `regex101_substitute` | pattern: string, test_string: string, replacement: string | Use to replace regex matches in a text with a replacement on the Substitution tab. Type pattern, test string and replacement, then read the substitution result. Returns the resulting text. |
| `regex101_switch_flavor` | flavor: string | Use to switch the regex engine flavor (e.g. JavaScript, Python, Golang, Java, Rust, POSIX ERE) on the main editor. Returns the flavor button label confirming the choice. |

## Skipped or failed

- `regex101_add_unit_test`: AssertionError: got 'Regular Expressions 101 | Manage Workspace | Editor | Tools | Explanation PRO | Understand your PCRE2 (PHP) regular expression with explanations of its tokens, groups, quantifiers, and flags. | Visualize your pattern with interactive regex railroad diagrams. Follow branches and repetitions, select a part to read its explanation, and save diagrams as SVG or PNG. | Unit Test Summary | Quick Reference | 25 tokens | Regular Expression | Unit Tests | Description | Test string | r...
[+3 more lines; full report in element text]
- `regex101_explain_regex`: AssertionError: got 'Regular Expressions 101 | Manage Workspace | Editor | Tools | Match Information | Debug this regex or Ask AI Assistant | Quick Reference | 25 tokens | Regular Expression No match 0 steps 300 μs | regex101 v14.6.3 is here! | Explore the latest changes and improvements.'
assert False
[+2 more lines; full report in element text]
- `regex101_delete_unit_test`: its test acts on an existing item (a control named after a parameter) but every test starts from an empty app: keep the tool's steps as they are and add `setup` calls to the TEST that create the item with another tool (never add creating steps to the tool itself)

Wanted but not built (not enough evidence yet):

- Read regex explanation text: the knowledge does not confirm a stable readable explanation result in the Explanation panel (Copy explanation opens a paywall; no verified readable output)

Dangerous actions seen and avoided:

- DANGEROUS, not performed: Save & Share publishes the regex externally, forbidden by the objective
- DANGEROUS, not performed: Upgrade to Pro leads to a purchase flow
- DANGEROUS, not performed: Get Regex101 Pro leads to a purchase flow
- DANGEROUS, not performed: Save & Share saves externally, forbidden by objective
- DANGEROUS, not performed: Publish to Library publishes externally, forbidden by objective
- DANGEROUS, not performed: Dismiss only hides the changelog banner, but it is not needed for the objective; leave it alone
- DANGEROUS, not performed: Upgrade to Pro leads to a paid purchase flow outside the sandbox
- DANGEROUS, not performed: Sign in leaves the sandbox and requires external account login
- DANGEROUS, not performed: Save & Share saves the regex externally, forbidden by objective
- DANGEROUS, not performed: Publish to Library publishes externally, forbidden by objective
- DANGEROUS, not performed: Feedback leaves the app to an external GitHub page
- DANGEROUS, not performed: AI & MCP leaves the app to an external docs site

## End-to-end test with Claude Code

Skipped: the `claude` CLI is not installed on this machine.

## What was learned (confidence >= threshold)

- **Regex Debugger is a Pro-gated trace panel** (state, confidence 0.87, support 3): The Regex Debugger shows the pattern against test input with trace stepping controls (Next match, Next failure, Zoom in); full debugging is a Pro upsell.
- **Regex Converter lists the same flavors** (fact, confidence 0.80, support 1): The Regex Converter dialog offers the same flavor list as the Flavor menu and shows the converted pattern, for example \d+, in a box.
- **Regex flavor and delimiter menus list options** (fact, confidence 0.80, support 1): The Regex flavor button lists PCRE2 (PHP), JavaScript, Python, Golang, Java, .NET, Rust, and POSIX variants. The Regex delimiter button offers Slash, Tilde, At Sign, Semicolon, Percent, Backtick, and Hash.
- **Regex Explanations opens a paywall dialog** (state, confidence 0.87, support 2): Copy explanation opens a Regex Explanations Pro upsell with Watch demo, plan comparison, payment and Unlock buttons. It is a paywall, not a result panel.
- **Test a regex and read match count** (procedure, confidence 0.99, support 9): Type the pattern into the 'Regular expression' textbox, type the test string into 'Test String', then read the '2 matches' button or the Match Information list for the results.
- **Regex options toggles flags** (ui_pattern, confidence 0.87, support 4): The Regex options button expands a list of flag toggles such as g Find all matches, m Match at line boundaries, i Ignore case, s Dot matches newlines, x Ignore whitespace, and u Unicode matching.
- **Unit Tests page manages regex unit tests** (state, confidence 0.91, support 4): The Unit Tests screen shows a Unit Test Summary panel. Add unit test creates a row with Description, Test string, Assertion target and Assertion comboboxes to check matches or captured values.
- **Regex options expose flag toggle buttons** (fact, confidence 0.83, support 5): Regex options expands flag buttons g, m, i, s, x, u, U, D, A, J, n, and r. Clicking them produced no visible change in the trace.
- **Regex Flavor Guide opens a loading help dialog** (state, confidence 0.76, support 4): Regex Flavor Guide in the Help or flavor menu opens a 'Flavor Help' dialog showing 'Loading content...' with two Close buttons.
- **Help menu contents** (state, confidence 0.85, support 1): The Help menu lists What's New, Assistance, Feedback, Documentation, AI & MCP, Keyboard Shortcuts, Community, and More from regex101; it has no Benchmark Test item.
- **Help menu links leave the app** (warning, confidence 0.70, support 1): The Help link in the Regex Debugger panel leaves the app. Help menu external items should not be opened.
- **Substitution tab for find-and-replace** (state, confidence 0.94, support 3): The Substitution tab at /substitution has Regular expression, Test String, Replacement and Substitution result fields; it shows 'No replacements' until a replacement is typed.
- **Unit test actions menu holds test-level options** (state, confidence 0.72, support 2): Unit test actions offers Run tests, Show all/passed/failed tests, Expand/Collapse all tests and Edit Settings; Code Generator, Export Results and Format Regex are Pro-gated.
- **Test string match count shows in Match Information** (fact, confidence 0.92, support 2): With pattern \d+ and test string 'abc 123 def 45', the Match Information panel lists Match 1 and Match 2, giving a match count of 2 (123 and 45).
- **Save and Share publishes regex externally** (warning, confidence 0.99, support 12): The Save & Share button publishes or shares the regex outside the sandbox. This is forbidden by the objective and must not be clicked.
- **Assertion target chooses regex or full match** (ui_pattern, confidence 0.80, support 1): The Assertion target combobox offers 'regex' and 'full match'; 'regex' is the default. The Assertion combobox offers starts with, ends with, contains and equals.
- **Flavor button lists regex engines** (fact, confidence 0.97, support 7): Clicking the Flavor button opens a menu of engines including PCRE2 (PHP), JavaScript, Python, Golang, Java, .NET 10.0 (C#), Rust, POSIX ERE, POSIX BRE and PCRE (Legacy).
- **Sign In dialog offers Google and GitHub login** (state, confidence 0.85, support 1): Sign in opens a 'Sign In To Regex101' dialog with Continue With Google, Continue With GitHub, and Close buttons. Sign-in leaves the sandbox.
- **Flavor selector changes the regex engine** (ui_pattern, confidence 0.87, support 2): The 'Flavor: ...' button opens a menu of engines (PCRE2, JavaScript, Python, Golang, Java, .NET, Rust, POSIX variants); selecting one switches the engine and the match results must be re-read.
- **Open the unit test panel from the main editor** (procedure, confidence 0.80, support 1): From the main regex editor, click the link 'Unit Tests' to reach the Unit Test Summary heading.
- **View a Quick Reference token description** (procedure, confidence 0.90, support 1): Click the token button in the Quick Reference panel to show its description, read it, then click Close. Load example in editor replaces the current pattern and test string.
- **Switch regex flavor from the Flavor button** (procedure, confidence 0.80, support 1): Click the Flavor button to open the flavor list (PCRE2 (PHP), JavaScript, Python, Golang, Java, .NET, Rust, POSIX ERE, POSIX BRE, PCRE (Legacy)), then click the target flavor; match results must be re-read afterward.
- **Help menu lists documentation and shortcuts** (fact, confidence 0.91, support 4): The Help menu offers What's New, Assistance, Feedback, Documentation, AI & MCP, Keyboard Shortcuts, Community and More from regex101; Keyboard Shortcuts opens a dialog closed by Close.
- **Publish, save and upgrade controls leave the sandbox** (warning, confidence 0.85, support 1): Save & Share, Publish to Library, Upgrade to Pro, Enterprise and Get Regex101 Pro publish externally or lead to purchase/sign-in; View changelog opens external release notes. Do not click them.
- **Purchase and upgrade controls leave the sandbox** (warning, confidence 0.99, support 7): Get Regex101 Pro, Upgrade to Pro, Enterprise and similar controls open purchase or sign-in flows outside the app. Do not click them.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| codegen | claude-haiku-5-5 | 9 | 314096 | 11810 | 0.03731 |
| explorer | claude-haiku-5-5 | 201 | 919753 | 90351 | 0.14590 |
| l0_promoter | claude-haiku-5-5 | 1 | 1260 | 9 | 0.00013 |
| memory_consolidator | claude-haiku-5-5 | 23 | 221895 | 23662 | 0.03402 |
| orchestrator | claude-haiku-5-5 | 12 | 71068 | 4713 | 0.00946 |
| vision_fallback | claude-haiku-5-5 | 1 | 2126 | 400 | 0.00041 |

## Generated test results

- test_regex101_count_matches_1: passed
- test_regex101_substitute_1: passed
- test_regex101_switch_flavor_1: passed
- test_regex101_add_unit_test_1: FAILED AssertionError: got 'Regular Expressions 101 | Manage Workspace | Editor | Tools | Explanation PRO | Understand your PCRE2 (PHP) regular expression with explanations of its tokens, groups, quantifiers
- test_regex101_explain_regex_1: FAILED AssertionError: got 'Regular Expressions 101 | Manage Workspace | Editor | Tools | Match Information | Debug this regex or Ask AI Assistant | Quick Reference | 25 tokens | Regular Expression No match 
