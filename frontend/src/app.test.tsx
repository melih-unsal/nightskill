import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { graphToMermaid } from "./pages/Learned";
import { buildFrames } from "./pages/Timeline";
import { describeEvent } from "./pages/Live";
import SlotScreen from "./components/SlotScreen";

vi.mock("./components/Mermaid", () => ({ default: ({ chart }: { chart: string }) => <pre data-testid="mermaid">{chart}</pre> }));

const run = { id: "calc-1", app: "calculator", goal: "g", status: "running", budget_usd: 0.5, cost_usd: 0.0123, created_at: "2026-01-01T00:00:00Z", summary: {} };
const event = (type: string, payload: Record<string, unknown>, agent = "explorer-1") => ({ run_id: "calc-1", type, agent_id: agent, payload, ts: "2026-01-01T00:00:01Z" });

const routes: Record<string, unknown> = {
  "/api/health": { ok: true, providers: ["anthropic"] },
  "/api/runs": [run],
  "/api/overview": { runs: 1, l3: 10, l2: 4, skills: 2, verified_skills: 1 },
  "/api/apps": [
    { name: "calculator", title: "Calculator", kind: "desktop", goal: "", available: true, reason: "" },
    { name: "libreoffice-calc", title: "LibreOffice Calc", kind: "desktop", goal: "", available: false, reason: "not installed in the sandbox (libreoffice not found)" },
  ],
  "/api/runs/calc-1": {
    run, alive: true, control: { mode: "running", step_seq: 0, speed: 1 },
    groups: [{ id: "calc-1-g1", key: "g1", title: "Basic arithmetic", objective: "Learn + - * /", tools: ["click"], budget: { max_steps: 20 }, depends_on: [], status: "running", steps: 3, cost_usd: 0.001, result: {} }],
    slots: [{ name: "slot1", index: 1, api_url: "http://x:7001", vnc_url: "http://x:6081/vnc.html?view_only=true" }],
  },
  "/api/runs/calc-2": {
    run: { ...run, id: "calc-2", status: "paused", pause_reason: "budget", budget_usd: 0.05, cost_usd: 0.0512 },
    alive: true, control: { mode: "paused", step_seq: 0, speed: 1, reason: "budget" }, groups: [], slots: [],
  },
  "/api/runs/calc-2/events": [],
  "/api/runs/calc-2/l1": {},
  "/api/runs/calc-3": {
    run: { ...run, id: "calc-3", status: "paused", pause_reason: "budget", budget_usd: 0.1, cost_usd: 0.09 },
    alive: true, control: { mode: "paused", step_seq: 0, speed: 1, reason: "budget" }, groups: [], slots: [],
  },
  "/api/runs/calc-3/events": [
    event("budget_reached", { cost_usd: 0.09, budget_usd: 0.1, reserve_usd: 0.01, todo_left: 14, next: ["menu 'Edit'", "menu item 'Preferences'"] }),
  ],
  "/api/runs/calc-3/l1": {},
  "/api/runs/web-1": {
    run: { ...run, id: "web-1", app: "event-desk", status: "paused", pause_reason: "otp" },
    alive: true, control: { mode: "running", step_seq: 0, speed: 1 }, groups: [], slots: [],
  },
  "/api/runs/web-1/events": [event("login", { phase: "code", host: "127.0.0.1" })],
  "/api/runs/web-1/l1": {},
  "/api/runs/web-1/input": { input: { request_id: "r1", kind: "otp", host: "127.0.0.1", prompt: "We sent a 6 digit security code to your phone ending in 47.", digits: 6 } },
  "/api/runs/web-2": {
    run: { ...run, id: "web-2", app: "event-desk", status: "paused", pause_reason: "credentials" },
    alive: true, control: { mode: "running", step_seq: 0, speed: 1 }, groups: [], slots: [],
  },
  "/api/runs/web-2/events": [],
  "/api/runs/web-2/l1": {},
  "/api/runs/web-2/input": { input: { request_id: "r2", kind: "credentials", host: "127.0.0.1", reason: "The first page of the app asks to log in.", user_label: "User name", pass_label: "Password" } },
  "/api/runs/web-3": {
    run: { ...run, id: "web-3", app: "portal", status: "paused", pause_reason: "sso" },
    alive: true, control: { mode: "running", step_seq: 0, speed: 1 }, groups: [], slots: [],
  },
  "/api/runs/web-3/events": [],
  "/api/runs/web-3/l1": {},
  "/api/runs/web-3/input": { input: { request_id: "r3", kind: "sso", host: "portal.acme.example", provider: "Google", how: "portal.acme.example signs in with Google. Sign in yourself, then say you are done." } },
  "/api/runs/calc-1/events": [
    event("observe", { step: 1, state_hash: "abc", window: "Calculator", screenshot: "runs/calc-1/shots/a.png", elements: 30, perception: "accessibility", slot: "slot1" }),
    event("action", { step: 1, describe: "click button '7'", ok: true, target: { bbox: [10, 10, 40, 30], name: "7" }, slot: "slot1" }),
  ],
  "/api/runs/calc-1/l1": { "explorer-1": event("l1", { query: "calculator", used_tokens: 100, budget_tokens: 1200, items: [{ id: 3, title: "Digits", text: "Buttons 0-9 type digits", confidence: 0.9, via: "vector" }] }) },
  "/api/memory/l0": [{ id: 1, text: "Never delete user data", scope: "cross_app", status: "approved", confidence: 0.95, occurrences: 5, source_l2: [], approved_by: "seed" }],
  "/api/memory/l2": [{ id: 3, app: "calculator", kind: "fact", title: "Digits", text: "Buttons 0-9 type digits", confidence: 0.9, support: 2, use_count: 1 }],
  "/api/apps/calculator/graph": { app: "calculator", states: [{ id: "abc", name: "Main", window: "Calculator", visits: 3 }], edges: [] },
  "/api/apps/calculator/skills": [{ id: 1, name: "calc_compute", status: "verified", description: "Computes", spec: { params: [{ name: "expression", type: "string" }], evidence: [3] } }],
  "/api/apps/calculator/outputs": { exists: true, path: "/outputs/calculator", files: ["report.md"], report: "# Report\n\n- one", server: "print(1)" },
  "/api/skill-agents": [
    { agent: "claude", label: "Claude Code", dir: "~/.claude/skills", commands: { nightskill: "nightskill install-skills calculator --agent claude", copy: "cp claude", requirements: "pip install -r req", mcp: "claude mcp add nightskill-calculator" } },
    { agent: "codex", label: "Codex", dir: "~/.agents/skills", note: "The shared Agent Skills folder.", commands: { nightskill: "nightskill install-skills calculator --agent codex", copy: "cp codex", requirements: "pip install -r req", mcp: "codex mcp add nightskill-calculator" } },
  ],
  "/api/apps/calculator/install-skills": {
    agent: "codex", installed: [], skipped: [], error: "~/.codex does not exist on this machine",
    commands: { nightskill: "nightskill install-skills calculator --agent codex", copy: "cp codex", requirements: "pip install -r req", mcp: "codex mcp add nightskill-calculator" },
  },
  "/api/tools": [
    { name: "book_add", app: "book", title: "Book", kind: "desktop", description: "Adds an expense.", reads: false, untested: "", params: [{ name: "date", type: "string" }, { name: "amount", type: "number" }, { name: "memo", type: "string", optional: true }] },
    { name: "calc_compute", app: "calculator", title: "Calculator", kind: "desktop", description: "Computes.", reads: true, untested: "", params: [] },
  ],
  "/api/agents": [{ agent: "claude", label: "Claude Code", here: true }, { agent: "cursor", label: "Cursor", here: true }, { agent: "gemini", label: "Gemini CLI", here: false }],
  "/api/tools-of/book/connect": { agent: "cursor", label: "Cursor", connected: true, skills: 2, skipped: [], error: "", command: "" },
  "/api/tools/book_add/call": { result: "added" },
  "/api/table-runs": [],
  "/api/tables": { name: "bank.csv", columns: ["Date", "Total", "Memo"], rows: 100, first: [] },
  "/api/tools/book_add/check-table": { rows: 100, left: 98, done: 1, unsure: 1, bad: 0, problems: [], unused: [], columns: {}, first: [{ row: 2, call: "book_add(date=\"2026-12-01\")" }] },
  "/api/tools/book_add/run-table": { id: "r1", tool: "book_add", table: "bank.csv", running: true, total: 98, ran: 20, done: 18, failed: 2, unsure: 0, seconds: 40, seconds_left: 156, trouble: [{ row: 7, status: "failed", why: "no such date" }], last: "", stopped: "", error: "", has_result: false },
  "/api/cost": { total_usd: 0.01, calls: 3, vision_calls: 0, all_time_usd: 0.01, global_max_usd: 4.5, langfuse_url: "http://lf", by_model: [{ key: "claude-haiku-5-5", calls: 3, input_tokens: 10, output_tokens: 5, cache_read_tokens: 0, cost_usd: 0.01 }], by_role: [], by_agent: [], by_group: [], by_run: [], by_alias: [], entries: [] },
  "/api/settings": {
    providers: [{ name: "anthropic", kind: "anthropic", enabled: true, reason: "API key found", tiers: { SMALL: "claude-haiku-5-5", MEDIUM: "claude-sonnet-5-5", LARGE: "claude-opus-5-5" } }],
    roles: [{ role: "explorer", configured: "ANTHROPIC.SMALL", model_id: "claude-haiku-5-5", params: { effort: "low" } }],
    settings: { max_parallel_agents: 2, max_run_usd: 0.5, browser_sessions: true, human_mouse: "auto", site_login: true }, pricing: {}, queue_backend: "hatchet",
    embedding: { provider: "local", model: "Qwen/Qwen3-Embedding-0.6B", dim: 1024 }, urls: { langfuse: "l", grafana: "g", api: "a" },
    sessions: [{ host: "bank.example", cookies: 3, origins: 1, saved_at: 1765000000 }],
    credentials: [{ host: "intranet.example", username: "svc-nightskill", saved_at: 1765000000 }],
  },
};

beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn(async (input: string) => {
    const path = String(input).split("?")[0];
    const body = routes[path];
    return { ok: body !== undefined, status: body === undefined ? 404 : 200, statusText: "x", json: async () => body ?? { detail: "nf" } };
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const at = (path: string) => render(<MemoryRouter initialEntries={[path]}><App /></MemoryRouter>);

describe("pages render", () => {
  it("runs", async () => {
    at("/");
    expect(await screen.findByText("Learn an app overnight")).toBeInTheDocument();
    expect(await screen.findByText("calc-1")).toBeInTheDocument();
    // No dropdown: the user types what to learn.
    expect(screen.queryByRole("combobox", { name: "App" })).toBeNull();
    expect(await screen.findByLabelText("App to learn")).toBeInTheDocument();
  });
  it("finds an app, asks before installing it, then offers to start", async () => {
    const posted: string[] = [];
    vi.stubGlobal("fetch", vi.fn(async (input: string, init?: RequestInit) => {
      const path = String(input).split("?")[0];
      if (init?.method === "POST") posted.push(path);
      const body = routes[path];
      return { ok: body !== undefined, status: body === undefined ? 404 : 200, statusText: "x", json: async () => body ?? { detail: "nf" } };
    }));
    routes["/api/apps/find"] = {
      status: "confirm", query: "a spreadsheet", message: "Did you mean Gnumeric? It is not in the sandbox yet: install it with apt?",
      candidates: [{ key: "apt:gnumeric", source: "apt", title: "Gnumeric", package: "gnumeric", install: true, description: "spreadsheet application", reason: "a spreadsheet" }],
    };
    routes["/api/apps/accept"] = { name: "gnumeric", title: "Gnumeric", kind: "desktop" };
    at("/");
    fireEvent.change(await screen.findByLabelText("App to learn"), { target: { value: "a spreadsheet" } });
    fireEvent.click(screen.getByRole("button", { name: "Find app" }));
    expect(await screen.findByText(/Did you mean Gnumeric\?/)).toBeInTheDocument();
    expect(posted).toEqual(["/api/apps/find"]); // asked, nothing installed yet
    expect(screen.queryByRole("button", { name: "Start learning" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Yes, install gnumeric with apt" }));
    expect(await screen.findByRole("button", { name: "Start learning" })).toBeInTheDocument();
    expect(posted).toEqual(["/api/apps/find", "/api/apps/accept"]);
    expect(screen.getByPlaceholderText("budget $0.50 (default)")).toBeInTheDocument();
    // What to learn is optional: the tasks typed there go with the run, one per line
    expect(screen.getByText("What should it learn?")).toBeInTheDocument();
    const runsBefore = routes["/api/runs"];
    routes["/api/runs"] = { ...run, id: "gn-1", app: "gnumeric" };
    const sent: unknown[] = [];
    const fetchMock = globalThis.fetch as unknown as ReturnType<typeof vi.fn>;
    const inner = fetchMock.getMockImplementation()!;
    fetchMock.mockImplementation(async (input: string, init?: RequestInit) => {
      if (init?.method === "POST" && String(input).endsWith("/api/runs")) sent.push(JSON.parse(String(init.body)));
      return inner(input, init);
    });
    fireEvent.change(screen.getByLabelText("Tasks to learn"), { target: { value: "- sum a column\n\n2. sort rows; sum a column" } });
    fireEvent.click(screen.getByRole("button", { name: "Start learning" }));
    await waitFor(() => expect(sent).toEqual([{ app: "gnumeric", budget_usd: null, targets: ["sum a column", "sort rows"] }]));
    routes["/api/runs"] = runsBefore;
    delete routes["/api/apps/find"];
    delete routes["/api/apps/accept"];
  });
  it("says on the slot why the app was restarted, until the agent acts again", async () => {
    const before = routes["/api/runs/calc-1/events"];
    routes["/api/runs/calc-1/events"] = [
      ...(before as unknown[]),
      event("app_restart", { slot: "slot1", reason: "test", detail: "calc_add" }, "verifier"),
    ];
    at("/live/calc-1");
    expect(await screen.findByRole("status")).toHaveTextContent("App restarted: fresh start to test calc_add");
    routes["/api/runs/calc-1/events"] = [...(before as unknown[]), event("app_restart", { slot: "slot1", reason: "group", detail: "B. Menus" }),
      event("action", { step: 2, describe: "click 'File'", ok: true, slot: "slot1" })];
    cleanup();
    at("/live/calc-1");
    expect((await screen.findAllByText(/click 'File'/)).length).toBeGreaterThan(0);
    expect(screen.queryByRole("status")).toBeNull();
    routes["/api/runs/calc-1/events"] = before;
  });
  it("shows the agent's todo list under its slot", async () => {
    const before = routes["/api/runs/calc-1/events"];
    routes["/api/runs/calc-1/events"] = [...(before as unknown[]),
      event("todo", { slot: "slot1", left: 7, done: 4, added: 3, screen: "Edit menu", next: ["menu 'View'", "menu item 'Copy'"] })];
    at("/live/calc-1");
    expect(await screen.findByText(/7 left · 4 done/)).toBeInTheDocument();
    expect(screen.getByText(/next: menu 'View', menu item 'Copy'/)).toBeInTheDocument();
    routes["/api/runs/calc-1/events"] = before;
  });
  it("live with plan, controls, slot and L1", async () => {
    at("/live/calc-1");
    expect(await screen.findByText(/Basic arithmetic/)).toBeInTheDocument();
    expect(screen.getByRole("toolbar", { name: "Run controls" })).toBeInTheDocument();
    expect(screen.getByTitle("desktop slot1")).toBeInTheDocument();
    expect(await screen.findByText("Digits")).toBeInTheDocument();
    expect(screen.getByText("$0.0123")).toBeInTheDocument();
  });
  it("asks to raise the budget when a run pauses on it, ready to resume in one click", async () => {
    at("/live/calc-2");
    const dialog = await screen.findByRole("dialog", { name: "Budget reached" });
    const input = screen.getByLabelText("New budget") as HTMLInputElement;
    await waitFor(() => expect(input.value).toBe("0.10")); // twice the old budget, filled in after the dialog opens
    expect(screen.getByRole("button", { name: "Raise and resume" })).toBeEnabled();
    fireEvent.click(screen.getByRole("button", { name: "Later" }));
    await waitFor(() => expect(dialog).not.toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: "raise budget" }));
    expect(await screen.findByRole("dialog", { name: "Budget reached" })).toBeInTheDocument();
  });

  it("asks before the budget runs out while parts of the app are unexplored, and can finish with what it learned", async () => {
    const posted: { path: string; body: string }[] = [];
    vi.stubGlobal("fetch", vi.fn(async (input: string, init?: RequestInit) => {
      const path = String(input).split("?")[0];
      if (init?.method === "POST") posted.push({ path, body: String(init.body) });
      const body = routes[path] ?? (init?.method === "POST" ? {} : undefined);
      return { ok: body !== undefined, status: body === undefined ? 404 : 200, statusText: "x", json: async () => body ?? { detail: "nf" } };
    }));
    at("/live/calc-3");
    expect(await screen.findByRole("heading", { name: "Keep exploring?" })).toBeInTheDocument();
    expect(screen.getByText(/14 menus, tabs and buttons/)).toBeInTheDocument();
    expect(screen.getByText(/menu item 'Preferences'/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Finish with what it learned" }));
    await waitFor(() => expect(posted).toContainEqual({ path: "/api/runs/calc-3/control", body: JSON.stringify({ action: "wrap_up" }) }));
  });

  it("timeline", async () => {
    at("/timeline/calc-1");
    expect(await screen.findByLabelText("Scrub")).toBeInTheDocument();
    expect(screen.getByAltText("screen at this step")).toHaveAttribute("src", "/api/files/runs/calc-1/shots/a.png");
  });
  it("memory", async () => {
    at("/memory");
    expect(await screen.findByText("Never delete user data")).toBeInTheDocument();
    expect(screen.getByTestId("mermaid").textContent).toContain("L3");
  });
  it("learned", async () => {
    at("/learned/calculator");
    expect(await screen.findByText("calc_compute")).toBeInTheDocument();
    expect(await screen.findByText("Install skills into Claude Code")).toBeInTheDocument();
  });
  it("installs skills into another coding agent, or shows the commands to run", async () => {
    vi.stubGlobal("confirm", () => true);
    at("/learned/calculator");
    await screen.findByText("Install skills into Claude Code");
    fireEvent.change(screen.getByLabelText("Coding agent"), { target: { value: "codex" } });
    fireEvent.click(screen.getByRole("button", { name: "Install skills into Codex" }));
    expect(await screen.findByText(/cannot reach your home folder/)).toBeInTheDocument();
    expect(screen.getByText("nightskill install-skills calculator --agent codex")).toBeInTheDocument();
    expect(screen.getByText("codex mcp add nightskill-calculator")).toBeInTheDocument();
    expect(screen.getByText("The shared Agent Skills folder.")).toBeInTheDocument();
    localStorage.removeItem("nightskill.skillAgent");
  });
  it("cost", async () => {
    at("/cost");
    expect(await screen.findByText("By model")).toBeInTheDocument();
    await waitFor(() => expect(screen.getAllByText("claude-haiku-5-5").length).toBeGreaterThan(0));
  });
  it("settings", async () => {
    at("/settings");
    expect(await screen.findByText("Model providers")).toBeInTheDocument();
    expect(screen.getByLabelText("model for explorer")).toHaveValue("ANTHROPIC.SMALL");
    expect(screen.getByLabelText("use saved browser sessions")).toBeChecked();
    expect(screen.getByLabelText("move the mouse like a person")).toHaveValue("auto");
    expect(screen.getByText("bank.example")).toBeInTheDocument();
    expect(screen.getByLabelText("log in to sites")).toBeChecked();
    expect(screen.getByText("intranet.example")).toBeInTheDocument();
    expect(screen.getByText("svc-nightskill")).toBeInTheDocument();
    expect(screen.queryByText(/hunter2/)).not.toBeInTheDocument();
  });

  const posting = (posted: { path: string; body: any }[]) => vi.stubGlobal("fetch", vi.fn(async (input: string, init?: RequestInit) => {
    const path = String(input).split("?")[0];
    if (init?.method === "POST" || init?.method === "PUT") posted.push({ path, body: JSON.parse(String(init.body)) });
    const body = routes[path] ?? (init?.method && init.method !== "GET" ? {} : undefined);
    return { ok: body !== undefined, status: body === undefined ? 404 : 200, statusText: "x", json: async () => body ?? { detail: "nf" } };
  }));

  it("asks for the 2FA code a run waits on, and sends it", async () => {
    const posted: { path: string; body: any }[] = [];
    posting(posted);
    at("/live/web-1");
    const dialog = await screen.findByRole("dialog", { name: "Security code needed" });
    expect(screen.getByText(/phone ending in 47/)).toBeInTheDocument();
    // On a slow machine the page's next poll can render the dialog again between typing and clicking: type and
    // click on the dialog as it is now until the code is sent.
    await waitFor(() => {
      fireEvent.change(screen.getByLabelText("Security code"), { target: { value: "482913" } });
      fireEvent.click(screen.getByRole("button", { name: "Verify" }));
      expect(posted).toContainEqual({ path: "/api/runs/web-1/input", body: { request_id: "r1", action: "submit", save: true, code: "482913" } });
    });
    await waitFor(() => expect(dialog).not.toBeInTheDocument());
  });

  it("asks you to sign in with Google yourself, and goes on when you have", async () => {
    const posted: { path: string; body: any }[] = [];
    posting(posted);
    at("/live/web-3");
    expect(await screen.findByRole("dialog", { name: "Sign in needed" })).toBeInTheDocument();
    expect(screen.getByText(/never types a password into Google/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "I have signed in" }));
    await waitFor(() => expect(posted).toContainEqual({ path: "/api/runs/web-3/input", body: { request_id: "r3", action: "submit", save: true } }));
  });

  it("asks for a site's login, or goes on without it", async () => {
    const posted: { path: string; body: any }[] = [];
    posting(posted);
    at("/live/web-2");
    expect(await screen.findByRole("dialog", { name: "Log in" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Log in" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Continue without logging in" }));
    await waitFor(() => expect(posted).toContainEqual({ path: "/api/runs/web-2/input", body: { request_id: "r2", action: "skip", save: true } }));
  });

  it("saves a site login from settings", async () => {
    const posted: { path: string; body: any }[] = [];
    posting(posted);
    at("/settings");
    await screen.findByText("Site logins");
    fireEvent.change(screen.getByLabelText("Site"), { target: { value: "https://intranet.example" } });
    fireEvent.change(screen.getByLabelText("Login user"), { target: { value: "svc" } });
    fireEvent.change(screen.getByLabelText("Login password"), { target: { value: "pw" } });
    fireEvent.click(screen.getByRole("button", { name: "Save login" }));
    await waitFor(() => expect(posted).toContainEqual({ path: "/api/credentials", body: { site: "https://intranet.example", username: "svc", password: "pw" } }));
  });
});

describe("tools", () => {
  const posted: { path: string; body: any }[] = [];
  beforeEach(() => {
    posted.length = 0;
    const plain = globalThis.fetch;
    vi.stubGlobal("fetch", vi.fn(async (input: string, init?: RequestInit) => {
      if (init?.method === "POST") posted.push({ path: String(input), body: typeof init.body === "string" ? JSON.parse(init.body) : init.body });
      return plain(input);
    }));
  });
  it("runs a tool once with what is typed", async () => {
    at("/tools/book_add");
    fireEvent.change(await screen.findByLabelText("date"), { target: { value: "2026-12-01" } });
    fireEvent.click(screen.getByRole("button", { name: "Run" }));
    expect(await screen.findByText("added")).toBeInTheDocument();
    expect(posted[0]).toEqual({ path: "/api/tools/book_add/call", body: { params: { date: "2026-12-01" } } });
  });
  it("runs a table with a progress bar: columns by name, the rest chosen", async () => {
    at("/tools/book_add");
    fireEvent.click(await screen.findByRole("tab", { name: "Run for a table" }));
    fireEvent.change(screen.getByLabelText("Table (CSV or Excel)"), { target: { files: [new File(["x"], "bank.csv")] } });
    expect(await screen.findByLabelText("Column for date")).toHaveValue("Date");
    expect(screen.getByLabelText("Column for amount")).toHaveValue(""); // "Total" is not guessed
    fireEvent.change(screen.getByLabelText("Column for amount"), { target: { value: "Total" } });
    fireEvent.click(await screen.findByRole("button", { name: "Run 98 rows" }));
    const bar = await screen.findByRole("progressbar", { name: "Rows done" });
    expect(bar).toHaveAttribute("aria-valuenow", "20");
    expect(screen.getByText("about 2 min 36 s left")).toBeInTheDocument();
    expect(screen.getByText("Row 7, failed: no such date")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Stop" })).toBeEnabled();
    expect(posted.find((p) => p.path.endsWith("/run-table"))?.body).toMatchObject({ table: "bank.csv", columns: { date: "Date", amount: "Total", memo: "Memo" }, limit: 0 });
  });
  it("installs an app into the agents that are here", async () => {
    at("/tools/book_add");
    expect(await screen.findByRole("button", { name: "Install to Gemini CLI" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Install to Cursor" }));
    expect(await screen.findByText(/Book is installed in Cursor/)).toBeInTheDocument();
    expect(posted).toEqual([{ path: "/api/tools-of/book/connect", body: { agent: "cursor" } }]);
  });
});

describe("helpers", () => {
  it("builds replay frames per observe", () => {
    const frames = buildFrames(routes["/api/runs/calc-1/events"] as any, null);
    expect(frames).toHaveLength(1);
    expect(frames[0].after[0].type).toBe("action");
  });
  it("turns the app graph into mermaid", () => {
    const m = graphToMermaid({ states: [{ id: "a", name: "Main", visits: 1 }, { id: "b", name: "Menu", visits: 1 }], edges: [{ from: "a", to: "b", description: "open menu" }, { from: "a", to: "?", dangerous: true, description: "Delete all" }] });
    expect(m).toContain('s0 -- "open menu" --> s1');
    expect(m).toContain("⚠");
  });
  it("describes events", () => {
    expect(describeEvent(event("action", { describe: "click '7'", ok: true }) as any)).toContain("click '7'");
    expect(describeEvent(event("app_restart", { slot: "slot1", reason: "reset", detail: "stuck in a dialog" }) as any))
      .toBe("App restarted by the agent: stuck in a dialog (slot1)");
    expect(describeEvent(event("todo", { left: 5, done: 2, added: 3, screen: "Edit", next: ["menu 'View'"] }) as any))
      .toBe(`todo: 5 left, 2 done, +3 from "Edit". Next: menu 'View'`);
    expect(describeEvent(event("login", { phase: "done", host: "desk.example", session_saved: true }) as any))
      .toBe("login: logged in to desk.example, session saved (no 2FA next time)");
    expect(describeEvent(event("input_answered", { kind: "otp", answer: "submit" }) as any)).toBe("you answered (code)");
  });
  it("streams Linux slots through noVNC and polls screenshots of Windows and macOS daemons", () => {
    const linux = { name: "slot1", index: 1, api_url: "http://desktop:7001", vnc_url: "http://x:6081/vnc.html", platform: "linux" };
    const win = { name: "win1", index: 100, api_url: "http://host:7101", vnc_url: "", platform: "windows" };
    const a = render(<SlotScreen slot={linux} boxes={[]} screen={[1280, 800]} />);
    expect(a.container.querySelector("iframe")?.getAttribute("src")).toBe("http://x:6081/embed.html");
    const b = render(<SlotScreen slot={win} boxes={[]} screen={[1280, 800]} />);
    expect(b.container.querySelector("img")?.getAttribute("src")).toContain("/api/sandbox/slots/win1/screenshot");
  });
});
