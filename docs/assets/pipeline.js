/* The interactive pipeline on docs/pipeline.md: click a stage to read what it does, or play one capability
   of LibreOffice Writer through every stage. Plain JavaScript, no library. Material for MkDocs loads pages
   without a full reload (navigation.instant), so the widget is set up on every page change. */
(function () {
  const STAGES = [
    {
      id: "research", title: "Research", sub: "what the app is",
      what: "Before anything is clicked, a small research subagent searches the web (Tavily by default, Brave or DuckDuckGo if you prefer) for what the app is for, the tasks people do with it and how, and which actions would be harmful in a real account (sending, posting, deleting your data). The tasks you named with -t come first; without -t it lists the app's main tasks. The brief is cached for two weeks.",
      out: "A research brief: what the app is, its tasks with their menu paths, and the actions to avoid.",
      example: "Writer: 'Find and Replace: Edit > Find and Replace (ctrl+h)'; risky: none. For Slack: 'Send a message' is marked risky, so explorers never press Send.",
    },
    {
      id: "look", title: "First look", sub: "the home screen",
      what: "The app starts in its own throwaway desktop (Xvfb with the accessibility bus) or browser. Web apps that ask for a login or a 2FA code ask you once; the password goes to the site's form only, never to a model. Then one vision call reads a screenshot of the home screen with its controls, so the first plan starts from what is really on the screen, matched against the research brief.",
      out: "An app on the screen, read through its accessibility tree, and a first plan from its home screen.",
      example: "Writer opens on an empty document; the vision call sees the menu bar, the Formatting toolbar and the sidebar, and plans 'Find and Replace' through Edit.",
    },
    {
      id: "explore", title: "Explore", sub: "toward the targets",
      what: "Explorers work through the plan. With targets (nightskill learn writer -t 'find and replace'), each group does one task end to end and stops when it is reached; the run stops when every target is. Without targets they click every menu, tab and button they see; each one goes on a shared todo list until somebody tried it. The model is called only for screens nobody has seen, and an action the research marked risky is never pressed.",
      out: "The app graph: every screen, and every action with what it changed.",
      example: "ctrl+h opens Find and Replace: text 'Find', text 'Replace', and the buttons Find All, Replace and Replace All. Four nights of Writer recorded 1,300 actions.",
    },
    {
      id: "catalog", title: "Catalog", sub: "what each path is for",
      what: "Every path of the graph (the shortest route from the first screen, then one action) goes to the model with what it changed and the controls of the screen it opened. The model names the capability and its arguments, with example values and the options the screen offers, or says the path is only navigation or does nothing. The model sees the catalog and names a copy (a toolbar button, its menu item and its shortcut are one capability); a capability close to one in the catalog by embedding similarity is checked as well. A copy keeps its route, so codegen also sees the dialog it opens.",
      out: "A catalog of capabilities, each with its route and arguments.",
      example: "C#16 Replace all occurrences of text in the document [args: find_text, e.g. 'hello world'; replace_text, e.g. 'hi there']. The Match case check box is an option of it, not a capability of its own.",
    },
    {
      id: "tasks", title: "Tasks", sub: "do it end to end",
      what: "The planner sends task groups to the capabilities nobody did yet, five per group: type sample text, select it, use the capability with its example values, confirm, read what changed, and write down the controls used.",
      out: "Procedures that worked, with the exact controls, in the raw memory.",
      example: "A 'Use:' group writes sample text, opens Find and Replace, types both fields, clicks Replace All and reads the document back.",
    },
    {
      id: "memory", title: "Memory", sub: "dreaming",
      what: "Background jobs turn the raw log (L3) into consolidated knowledge (L2) while the agents work, and promote what holds in every app to shared rules (L0). Each agent builds on what the others found.",
      out: "Confident knowledge items, the evidence tools are built from.",
      example: "L2: 'Find and Replace text fields append typed text': select the field (ctrl+a) before typing into it.",
    },
    {
      id: "codegen", title: "Codegen", sub: "one tool per capability",
      what: "Codegen builds a tool for each capability from its recorded route and the controls of the screen it opens, in parallel batches. Before any test, every control a tool names must be one the exploration saw, with that role, and every test value of an argument that picks a control must be the name of one: a test never fails because its argument names nothing.",
      out: "Tool specs: steps, arguments, tests.",
      example: "libreoffice_writer_find_replace(find, replace): Escape, click the document, ctrl+h, ctrl+a and type {find} into text 'Find', ctrl+a and type {replace} into text 'Replace', click Replace All, Escape, read the document.",
    },
    {
      id: "test", title: "Test", sub: "on a fresh copy",
      what: "Every tool is tested on a fresh copy of the app, on every free slot at once, with the tools earlier runs verified, which ship again only if they still pass. A test must show the tool's effect, the tool must work twice in a row, a lookup must answer another input differently, and a tool that makes rows disappear is marked destructive. A failed test goes back to codegen with its output and the route.",
      out: "Verified tools only.",
      example: "Setup writes 'apple banana apple'; the tool replaces apple with pear; the test expects 'pear banana pear' and passes on a fresh copy.",
    },
    {
      id: "ship", title: "Ship", sub: "MCP server and skills",
      what: "The verified tools become a FastMCP server with tool hints (destructive, read-only), an Agent Skill per tool, and a report of what passed, what failed and why. One command installs them into Claude Code, Codex, Gemini CLI or any MCP client.",
      out: "outputs/<app>/: mcp_server/, skills/, report.md, app_graph.json.",
      example: "Claude Code calls libreoffice_writer_find_replace(find='apple', replace='pear') like any API.",
    },
  ];

  function setup(root) {
    if (!root || root.dataset.ready) return;
    root.dataset.ready = "1";
    root.innerHTML = "";
    const track = el("div", "ns-pipe-track");
    const panel = el("div", "ns-pipe-panel");
    panel.setAttribute("aria-live", "polite");
    const controls = el("div", "ns-pipe-controls");
    const play = el("button", "md-button md-button--primary", "Play an example");
    const stepBtn = el("button", "md-button", "Next stage");
    controls.append(play, stepBtn);
    const buttons = STAGES.map((s, i) => {
      const b = el("button", "ns-pipe-stage");
      b.type = "button";
      b.innerHTML = `<span class="ns-pipe-n">${i + 1}</span><span class="ns-pipe-t">${s.title}</span><span class="ns-pipe-s">${s.sub}</span>`;
      b.addEventListener("click", () => { stop(); show(i, true); });
      track.append(b);
      if (i < STAGES.length - 1) track.append(el("span", "ns-pipe-arrow", "\u2192"));
      return b;
    });
    root.append(track, controls, panel);

    let current = 0;
    let timer = null;
    function show(i, withExample) {
      current = i;
      buttons.forEach((b, j) => {
        b.classList.toggle("is-active", j === i);
        b.classList.toggle("is-done", withExample && timer !== null && j < i);
        b.setAttribute("aria-pressed", String(j === i));
      });
      const s = STAGES[i];
      panel.innerHTML = `<h3>${i + 1}. ${s.title}</h3><p>${s.what}</p>`
        + `<p><strong>Out:</strong> ${s.out}</p>`
        + (withExample ? `<p class="ns-pipe-example"><strong>In LibreOffice Writer:</strong> ${s.example}</p>` : "");
    }
    function stop() {
      if (timer !== null) clearInterval(timer);
      timer = null;
      play.textContent = "Play an example";
    }
    play.addEventListener("click", () => {
      if (timer !== null) { stop(); return; }
      play.textContent = "Pause";
      let i = 0;
      timer = 0;
      show(i, true);
      timer = setInterval(() => {
        i += 1;
        if (i >= STAGES.length) { stop(); return; }
        show(i, true);
      }, 3200);
    });
    stepBtn.addEventListener("click", () => { stop(); show((current + 1) % STAGES.length, true); });
    show(0, true);
  }

  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text) e.textContent = text;
    return e;
  }

  function init() { document.querySelectorAll("[data-ns-pipeline]").forEach(setup); }
  if (typeof document$ !== "undefined") document$.subscribe(init);  // eslint-disable-line no-undef
  else document.addEventListener("DOMContentLoaded", init);
})();
