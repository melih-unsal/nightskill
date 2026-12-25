---
title: Guides for automating apps, with and without AI agents
description: "32 guides with tested code and our own measurements: web forms from a CSV, Playwright errors, what browser agents cost, MCP servers, and desktop apps that have no API."
---

# Guides

How to automate apps that were not made for it. Each guide begins with the answer, the code in it was run unless the page says otherwise, and the numbers are our own measurements with the method next to them. You do not need nightskill for any of
them. We make it, so most pages end with a paragraph about what it does for the same problem.

## Web forms, tables and logins

For a page that you fill in or read again and again.

<div class="grid cards ns-guides" markdown>

-   [![](img/thumbs/fill-web-form-from-csv.jpg){ loading=lazy }](fill-web-form-from-csv.md)

    **[How to fill a web form from a CSV or Excel file](fill-web-form-from-csv.md)**

    Four ways to fill in the same web form for every row of a CSV file, with a tested Playwright script: 20 rows in 8.3 seconds.

-   [![](img/thumbs/bulk-data-entry-without-duplicates.jpg){ loading=lazy }](bulk-data-entry-without-duplicates.md)

    **[Bulk data entry with a script that never enters a row twice](bulk-data-entry-without-duplicates.md)**

    A script stops at row 312 of 500. Which rows are in the app?

-   [![](img/thumbs/web-table-to-csv.jpg){ loading=lazy }](web-table-to-csv.md)

    **[Export a web table to CSV when there is no export button](web-table-to-csv.md)**

    Read a table that is spread over several pages into a CSV file with 30 lines of Playwright, and compare the number of rows with what the site says, so that none is missing.

-   [![](img/thumbs/save-login-session-playwright.jpg){ loading=lazy }](save-login-session-playwright.md)

    **[Save a login session in Playwright and notice when it is over](save-login-session-playwright.md)**

    Keep a signed-in session with Playwright's storage_state, load it in the next run and sign in again only when it expired.

-   [![](img/thumbs/record-browser-task-with-inputs.jpg){ loading=lazy }](record-browser-task-with-inputs.md)

    **[Record a browser task and replay it with other inputs](record-browser-task-with-inputs.md)**

    Playwright codegen records your clicks with fixed values. How to turn such a recording into a function with inputs, wait for the right thing and read a result.

-   [![](img/thumbs/mcp-server-for-app-without-api.jpg){ loading=lazy }](mcp-server-for-app-without-api.md)

    **[Build an MCP server for a web app that has no API](mcp-server-for-app-without-api.md)**

    Give Claude Code or another agent an internal web app that has no API.

</div>

## Playwright, when it gets in your way

Errors and choices that everybody meets, each with a page to try.

<div class="grid cards ns-guides" markdown>

-   [![](img/thumbs/playwright-intercepts-pointer-events.jpg){ loading=lazy }](playwright-intercepts-pointer-events.md)

    **[Playwright: "element intercepts pointer events", four causes and fixes](playwright-intercepts-pointer-events.md)**

    What Playwright's 'intercepts pointer events' error means and how to fix it: a dialog, a loading mask, a sticky bar, or a label over a hidden checkbox.

-   [![](img/thumbs/playwright-cookie-banner.jpg){ loading=lazy }](playwright-cookie-banner.md)

    **[Playwright cookie banner: four ways to handle it, tested](playwright-cookie-banner.md)**

    How to get past a cookie consent banner in Playwright: click it, a locator handler, setting the consent cookie first, or hiding it.

-   [![](img/thumbs/selectors-that-survive-a-redesign.jpg){ loading=lazy }](selectors-that-survive-a-redesign.md)

    **[Which selectors survive a redesign? Six kinds, seven changes, one table](selectors-that-survive-a-redesign.md)**

    We changed a page in seven ways and tried XPath, CSS class, id, text, role and data-testid on each.

-   [![](img/thumbs/find-broken-links-console-errors-ci.jpg){ loading=lazy }](find-broken-links-console-errors-ci.md)

    **[Find broken links and console errors in CI with a real browser](find-broken-links-console-errors-ci.md)**

    A 35 line Playwright script opens every page of your site and fails the build on broken links, failed requests and script errors.

</div>

## What agents cost, and how to pay less

Tokens, seconds and dollars that we counted ourselves.

<div class="grid cards ns-guides" markdown>

-   [![](img/thumbs/browser-agent-cost.jpg){ loading=lazy }](browser-agent-cost.md)

    **[What does a browser agent cost? Seven real jobs, measured](browser-agent-cost.md)**

    Seven browser jobs with Claude Code and Playwright MCP cost $0.0045 to $0.0114 and took 8 to 20 seconds each.

-   [![](img/thumbs/playwright-mcp-token-usage.jpg){ loading=lazy }](playwright-mcp-token-usage.md)

    **[Playwright MCP token usage, measured: 350 to 56,109 tokens for one look](playwright-mcp-token-usage.md)**

    How many tokens Playwright MCP uses: 7,312 for its 25 tool definitions and 350 to 56,109 for one page snapshot.

-   [![](img/thumbs/mcp-tool-definitions-cost.jpg){ loading=lazy }](mcp-tool-definitions-cost.md)

    **[Too many MCP tools: what their definitions cost, measured](mcp-tool-definitions-cost.md)**

    20 MCP servers with 337 tools take 63,745 tokens before you ask anything.

-   [![](img/thumbs/computer-use-vs-mcp-tools.jpg){ loading=lazy }](computer-use-vs-mcp-tools.md)

    **[Computer use vs MCP tools: the same job in the same apps, measured](computer-use-vs-mcp-tools.md)**

    One message, two desktop apps, three runs each. An agent that looks at the screen needed $0.055 and 51 calls, the same agent with tools for the apps $0.005 and 11 calls.

-   [![](img/thumbs/claude-code-browser-session-to-script.jpg){ loading=lazy }](claude-code-browser-session-to-script.md)

    **[Turn what Claude Code did in the browser into a script](claude-code-browser-session-to-script.md)**

    Claude Code solves a browser job once. Three ways to keep the steps and run them again without tokens: ask for a script, read the session file, or let a tool watch.

-   [![](img/thumbs/run-agent-task-without-llm.jpg){ loading=lazy }](run-agent-task-without-llm.md)

    **[Run an agent's task again without the LLM, on a schedule](run-agent-task-without-llm.md)**

    An agent made a report from two desktop apps for $0.007. The same job as a saved command: 48 seconds, no model, and with new data in it.

-   [![](img/thumbs/local-models-for-agents.jpg){ loading=lazy }](local-models-for-agents.md)

    **[Local models for computer agents: how fast is Ollama without a GPU?](local-models-for-agents.md)**

    A 4B model with Ollama on 4 CPU cores needed 80 to 180 seconds for one agent step.

</div>

## Make it safe and keep it working

For tools that others rely on.

<div class="grid cards ns-guides" markdown>

-   [![](img/thumbs/test-mcp-server.jpg){ loading=lazy }](test-mcp-server.md)

    **[How to test an MCP server with pytest](test-mcp-server.md)**

    Test an MCP server through the protocol, the way an agent uses it: in memory with FastMCP's Client and pytest.

-   [![](img/thumbs/mcp-tool-permissions.jpg){ loading=lazy }](mcp-tool-permissions.md)

    **[MCP permissions: how to let an agent read an app but not delete anything](mcp-tool-permissions.md)**

    Block MCP tools that delete or send with deny rules in Claude Code, with a rule in the server itself, and with an account that has fewer rights.

-   [![](img/thumbs/prompt-injection-browser-agents.jpg){ loading=lazy }](prompt-injection-browser-agents.md)

    **[Prompt injection in browser agents: which hidden text reaches the model?](prompt-injection-browser-agents.md)**

    We hid a sentence in a web page in eleven ways. The accessibility snapshot that browser agents read passed on 7 of 11, white on white text and image alt text included.

-   [![](img/thumbs/tools-break-after-app-update.jpg){ loading=lazy }](tools-break-after-app-update.md)

    **[Automation breaks after an app update: find it early and repair less](tools-break-after-app-update.md)**

    UI scripts and agent tools break when an app is updated. How to notice it the same night instead of in the monthly report, which failures are dangerous, and how three broken tools were repaired for $0.03.

</div>

## Desktop apps

Apps with a window and no API.

<div class="grid cards ns-guides" markdown>

-   [![](img/thumbs/automate-desktop-app-without-api.jpg){ loading=lazy }](automate-desktop-app-without-api.md)

    **[How to automate a desktop app that has no API](automate-desktop-app-without-api.md)**

    Five ways to automate a desktop app without an API, from its command line to its accessibility tree.

-   [![](img/thumbs/run-gui-app-without-screen.jpg){ loading=lazy }](run-gui-app-without-screen.md)

    **[Run a GUI app without a screen (Xvfb) and take screenshots](run-gui-app-without-screen.md)**

    Start any desktop app on a virtual screen with Xvfb, on a server, in CI or next to your own work.

-   [![](img/thumbs/openclaw-desktop-apps.jpg){ loading=lazy }](openclaw-desktop-apps.md)

    **[OpenClaw with desktop apps: computer use or tools, and what each costs](openclaw-desktop-apps.md)**

    Let OpenClaw work in desktop apps such as LibreOffice or HomeBank.

-   [![](img/thumbs/automate-java-swing-app.jpg){ loading=lazy }](automate-java-swing-app.md)

    **[Automate a Java Swing app: why the tree is empty and how to fix it](automate-java-swing-app.md)**

    A Java Swing app shows no controls to automation tools until its accessibility bridge is on.

-   [![](img/thumbs/libreoffice-calc-ai-agent.jpg){ loading=lazy }](libreoffice-calc-ai-agent.md)

    **[LibreOffice Calc from an AI agent or a script: four ways](libreoffice-calc-ai-agent.md)**

    Convert, fill and chart LibreOffice Calc sheets without clicking: headless convert in 0.3 seconds, openpyxl, UNO, or tools that operate the open app.

-   [![](img/thumbs/gimp-with-ai-agent.jpg){ loading=lazy }](gimp-with-ai-agent.md)

    **[GIMP with Claude or another AI agent: batch mode, MCP or the window](gimp-with-ai-agent.md)**

    Three ways to let an AI agent edit images in GIMP. A Script-Fu one-liner scaled a picture in 1.6 seconds, 20 tool calls made five remixes of the Mona Lisa for $0.36.

-   [![](img/thumbs/inkscape-qr-code.jpg){ loading=lazy }](inkscape-qr-code.md)

    **[Make a QR code in Inkscape, by hand, by script or with an AI agent](inkscape-qr-code.md)**

    Inkscape has a QR code generator built in. Where the menu is, the command that makes a QR code as SVG and PNG in 1.2 seconds, the size it needs to be scanned, and an agent that makes a sticker from one sentence.

-   [![](img/thumbs/audacity-with-ai-agent.jpg){ loading=lazy }](audacity-with-ai-agent.md)

    **[Automate Audacity: scripting, ffmpeg or an AI agent](audacity-with-ai-agent.md)**

    How to automate Audacity with mod-script-pipe, macros or an agent, and when ffmpeg is the better tool.

-   [![](img/thumbs/obs-with-ai-agent.jpg){ loading=lazy }](obs-with-ai-agent.md)

    **[Set up OBS with an AI agent or a script: scenes, titles, profiles](obs-with-ai-agent.md)**

    Make OBS scenes, text sources and profiles without clicking: with obs-websocket and Python, by copying the scene file, or from one sentence with an AI agent.

-   [![](img/thumbs/homebank-monthly-report.jpg){ loading=lazy }](homebank-monthly-report.md)

    **[HomeBank monthly report: spending per category from the .xhb file](homebank-monthly-report.md)**

    Read a HomeBank file with 35 lines of Python and print what you spent per category, for one month or all time.

-   [![](img/thumbs/openrocket-optimization-ai.jpg){ loading=lazy }](openrocket-optimization-ai.md)

    **[Optimize an OpenRocket design with an AI agent: 317 m to 510 m](openrocket-optimization-ai.md)**

    Claude Code changed a model rocket in OpenRocket for 17 simulated flights and took it from 317 m to 510 m with the same motor, for $0.20.

</div>

