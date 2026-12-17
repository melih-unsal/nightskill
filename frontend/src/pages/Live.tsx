import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, usd, shortTime, type NsEvent, type Run, type RunDetail } from "../api";
import PlayerControls from "../components/PlayerControls";
import { boxFromTarget, type Box } from "../components/ScreenOverlay";
import SlotScreen from "../components/SlotScreen";
import InputDialog, { type InputQuestion } from "../components/InputDialog";
import StatusBadge from "../components/StatusBadge";
import { useEvents } from "../ws";

const FEED_TYPES = new Set(["decision", "action", "observe", "vision", "plan", "group_status", "group_result", "budget_reached",
  "run_status", "control", "generation", "l2", "l0", "agent_paused", "run_resumed", "app_restart", "todo", "login", "input_needed",
  "input_answered"]);

/** The login steps of a run (nightskill/agents/login.py). Never holds a password or a code. */
export function loginLabel(p: Record<string, any>): string {
  switch (p.phase) {
    case "fill": return `login: typing the saved login for ${p.host}${p.user ? ` (${p.user})` : ""}`;
    case "code": return `login: ${p.host} asks for a 2FA code, asking you`;
    case "refused": return `login: ${p.host} refused the login${p.error ? `: ${p.error}` : ""}`;
    case "done": return `login: logged in to ${p.host}${p.session_saved ? ", session saved (no 2FA next time)" : ""}`;
    case "session": return `login: ${p.host} opened with the saved session, no login needed`;
    case "declined": return `login: going on without logging in to ${p.host}, as far as it can`;
    default: return `login: ${p.phase ?? ""} ${p.host ?? ""}`;
  }
}

/** Why the app on a slot was closed and started again (see the app_restart events). */
export function restartLabel(p: Record<string, any>): string {
  switch (p.reason) {
    case "group": return `App restarted: fresh start for task group ${p.detail}`;
    case "test": return `App restarted: fresh start to test ${p.detail}`;
    case "reset": return `App restarted by the agent${p.detail ? `: ${p.detail}` : ""}`;
    case "recover": return "App restarted: it closed or stopped responding";
    default: return "App restarted";
  }
}

export function describeEvent(e: NsEvent): string {
  const p = e.payload ?? {};
  switch (e.type) {
    case "action": return `${p.ok === false ? "✗" : "→"} ${p.describe}${p.reason ? `  (${p.reason})` : ""}${p.error ? `  ${p.error}` : ""}`;
    case "observe": return `${p.new_state ? "new screen" : "screen"} "${p.window}" [${p.state_hash}] ${p.elements} elements${p.perception !== "accessibility" ? ` via ${p.perception}` : ""}${p.effect ? `  effect: ${p.effect}` : ""}`;
    case "decision": return `${p.state ?? ""}: ${(p.plan ?? []).join("; ")}`;
    case "vision": return `vision ${p.mode}: ${p.summary ?? p.description ?? ""}`;
    case "plan": return `plan v${p.iteration}: ${(p.groups ?? []).length} groups${p.todo_left ? `, ${p.todo_left} items unexplored` : ""}${p.done ? " (done)" : ""}. ${p.rationale ?? ""}`;
    case "group_status": return `group ${e.group_id} ${p.status}${p.slot ? ` on ${p.slot}` : ""}${p.status === "failed" && p.result?.summary ? `: ${p.result.summary.replace(/^failed: /, "")}` : ""}`;
    case "group_result": return `group ${e.group_id} finished: ${p.summary ?? ""}`;
    case "budget_reached": return p.todo_left
      ? `exploring budget used: ${usd(p.cost_usd)} of ${usd(p.budget_usd, 2)}, ${p.todo_left} items unexplored, asking to go on`
      : `budget reached: ${usd(p.cost_usd)} of ${usd(p.budget_usd, 2)}, run paused`;
    case "run_status": return `run ${p.status}${p.pause_reason ? ` (${p.pause_reason})` : ""}${p.error ? `: ${p.error}` : ""}`;
    case "control": return `control: ${p.mode}${p.reason ? ` (${p.reason})` : ""}${p.speed ? ` speed ${p.speed}x` : ""}`;
    case "generation": return `generation: ${p.phase}${p.verified !== undefined ? `, ${p.verified} verified, ${p.failed} failed` : ""}`;
    case "l2": return `dreaming: ${p.created ?? 0} new, ${p.merged ?? 0} merged L2 items`;
    case "todo": return p.note ? `${p.note} (${p.left} left)`
      : `todo: ${p.left} left, ${p.done} done${p.added ? `, +${p.added} from "${p.screen}"` : ""}${p.next?.length ? `. Next: ${p.next.slice(0, 3).join(", ")}` : ""}`;
    case "app_restart": return `${restartLabel(p)}${p.slot ? ` (${p.slot})` : ""}`;
    case "login": return loginLabel(p);
    case "input_needed": return p.kind === "otp" ? `asking you for the 2FA code of ${p.host}` : `asking you to log in to ${p.host}`;
    case "input_answered": return p.answer === "submit" ? `you answered (${p.kind === "otp" ? "code" : "login"})` : `you chose to go on without (${p.kind})`;
    case "l0": return `L0: ${JSON.stringify(p).slice(0, 120)}`;
    default: return JSON.stringify(p).slice(0, 160);
  }
}

export default function Live() {
  const { runId } = useParams();
  const nav = useNavigate();
  const [detail, setDetail] = useState<RunDetail | null>(null);
  const [events, setEvents] = useState<NsEvent[]>([]);
  const [l1, setL1] = useState<Record<string, NsEvent>>({});
  const [agent, setAgent] = useState<string | null>(null);
  // "Later" hides the budget dialog until the next budget_reached event or the header button.
  const [budgetDismissed, setBudgetDismissed] = useState(false);
  const [newBudget, setNewBudget] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [question, setQuestion] = useState<InputQuestion | null>(null);

  // No run in the URL: jump to the latest run.
  useEffect(() => {
    if (runId) return;
    api.get<Run[]>("/api/runs?limit=5").then((rs) => {
      const r = rs.find((x) => ["running", "paused", "queued"].includes(x.status)) ?? rs[0];
      if (r) nav(`/live/${r.id}`, { replace: true });
    }).catch(() => undefined);
  }, [runId, nav]);

  const load = useCallback(() => {
    if (!runId) return;
    api.get<RunDetail>(`/api/runs/${runId}`).then((d) => {
      setDetail(d);
    }).catch((e) => setError(e.message));
  }, [runId]);

  useEffect(() => {
    if (!runId) return;
    load();
    api.get<NsEvent[]>(`/api/runs/${runId}/events?tail=300`).then(setEvents).catch(() => undefined);
    api.get<Record<string, NsEvent>>(`/api/runs/${runId}/l1`).then(setL1).catch(() => undefined);
    api.get<{ input: InputQuestion | null }>(`/api/runs/${runId}/input`).then((r) => setQuestion(r.input)).catch(() => undefined);
  }, [runId, load]);

  const connected = useEvents(runId ?? undefined, (e) => {
    setEvents((prev) => [...prev.slice(-400), e]);
    if (e.type === "l1" && e.agent_id) setL1((prev) => ({ ...prev, [e.agent_id!]: e }));
    if (e.type === "cost" && e.payload.run_cost_usd != null) {
      setDetail((d) => (d ? { ...d, run: { ...d.run, cost_usd: e.payload.run_cost_usd } } : d));
    }
    if (e.type === "budget_reached") setBudgetDismissed(false);
    if (e.type === "input_needed") setQuestion(e.payload as InputQuestion);
    if (e.type === "input_answered") setQuestion((q) => (q && q.request_id === e.payload.request_id ? null : q));
    if (["run_status", "group_status", "plan", "control", "slot", "group_result", "budget"].includes(e.type)) load();
  });

  const screen = detail?.screen ?? [1280, 800];

  const budgetPaused = detail?.run.status === "paused" && detail.run.pause_reason === "budget";
  const showBudget = budgetPaused && !budgetDismissed;
  // One click to go on: twice the old budget, and at least 5 cents over what is already spent.
  const suggested = detail ? Math.max(detail.run.budget_usd * 2, detail.run.cost_usd + 0.05).toFixed(2) : "";
  useEffect(() => {
    if (showBudget) setNewBudget(suggested);
    // Only when the dialog opens: afterwards the field is the user's.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [showBudget]);

  // Which agent is on which slot, and the latest action box per slot.
  const slotState = useMemo(() => {
    const bySlot: Record<string, { agent?: string; boxes: Box[]; last?: string; group?: string; restart?: string; todo?: { left: number; done: number; next: string[] } }> = {};
    for (const e of events) {
      const slot = e.payload?.slot;
      if (!slot) continue;
      const s = (bySlot[slot] ??= { boxes: [] });
      if (e.type === "group_status" && e.payload.status === "running") {
        s.agent = e.agent_id ?? undefined;
        s.group = e.group_id ?? undefined;
      }
      if (e.type === "slot" && e.payload.action === "release") {
        s.agent = undefined;
        s.boxes = [];
        s.restart = undefined;
      }
      if (e.type === "todo") s.todo = { left: e.payload.left, done: e.payload.done, next: e.payload.next ?? [] };
      if (e.type === "group_status" && e.payload.status === "running") s.todo = undefined;
      if (e.type === "app_restart") {
        // Shown on the screen until the agent acts again (tests run without action events,
        // so during testing it names the tool being tested until the next test).
        s.restart = restartLabel(e.payload);
        s.boxes = [];
        s.last = s.restart;
      }
      if (e.type === "action") {
        s.restart = undefined;
        s.agent = e.agent_id ?? s.agent;
        const b = boxFromTarget(e.payload.target, e.payload.point);
        s.boxes = b ? [b] : [];
        s.last = e.payload.describe;
      }
    }
    return bySlot;
  }, [events]);

  const agents = useMemo(() => Array.from(new Set(events.map((e) => e.agent_id).filter(Boolean))) as string[], [events]);
  const selected = agent ?? Object.keys(l1)[0] ?? null;
  const feed = events.filter((e) => FEED_TYPES.has(e.type) && (!agent || e.agent_id === agent || !e.agent_id)).slice(-120).reverse();

  if (!runId) return <div className="page"><p className="muted">No runs yet. <Link to="/">Start one.</Link></p></div>;
  if (!detail) return <div className="page"><p className="muted">{error ?? "Loading..."}</p></div>;
  const { run, groups, control } = detail;
  const pct = Math.min(100, (run.cost_usd / Math.max(run.budget_usd, 1e-9)) * 100);
  const finished = ["done", "stopped", "failed"].includes(run.status);

  // The orchestrator asks before the budget is gone when parts of the app are still unexplored.
  const asked = [...events].reverse().find((e) => e.type === "budget_reached")?.payload;
  const todoLeft: number = asked?.todo_left ?? 0;
  const wrapUp = async () => {
    await api.post(`/api/runs/${run.id}/control`, { action: "wrap_up" });
    load();
  };

  const raise = async () => {
    await api.post(`/api/runs/${run.id}/budget`, { budget_usd: Number(newBudget), resume: true });
    load();
  };

  return (
    <div className="page live">
      <div className="live-head card">
        <div>
          <h1>{run.app} <StatusBadge status={run.status} /></h1>
          <div className="muted small">
            {run.id} · <span className={`dot ${connected ? "ok" : "bad"}`} /> {connected ? "live" : "reconnecting"} · control {control.mode}
            {run.pause_reason ? ` (${run.pause_reason})` : ""}
            {budgetPaused && !showBudget && <> · <button className="linklike" onClick={() => setBudgetDismissed(false)}>raise budget</button></>}
            {" · "}<Link to={`/timeline/${run.id}`}>replay</Link> · <Link to={`/learned/${run.app}`}>learned</Link>
          </div>
          {run.status === "failed" && run.error && <p className="error small" role="alert">{run.error}</p>}
        </div>
        <PlayerControls runId={run.id} mode={control.mode} speed={control.speed} status={run.status} onChange={load} />
        <div className="costbox" title="Spend of this run against its budget">
          <div className="value">{usd(run.cost_usd)}</div>
          <div className="meter"><div style={{ width: `${pct}%` }} className={pct > 90 ? "hot" : ""} /></div>
          <div className="muted small">of {usd(run.budget_usd, 2)} budget</div>
        </div>
      </div>

      <div className="slots">
        {detail.slots.map((s) => {
          const st = slotState[s.name];
          return (
            <div key={s.name} className="slot card">
              <div className="slot-head">
                <strong>{s.name}</strong>
                <span className="muted small">{st?.agent && !finished ? `${st.agent}` : "idle"}</span>
                {s.platform && s.platform !== "linux" && <span className="badge">{s.platform}</span>}
                {s.vnc_url && <a className="small" href={s.vnc_url.replace("view_only=true", "view_only=false")} target="_blank" rel="noreferrer">open</a>}
              </div>
              {/* A finished run no longer owns the slot: its last box would sit on whatever runs there now. */}
              <SlotScreen slot={s} boxes={finished ? [] : st?.boxes ?? []} screen={screen}
                notice={finished ? undefined : st?.restart} />
              <div className="muted small ellipsis">{st?.last ? (finished ? `last action of this run: ${st.last}` : st.last) : " "}</div>
              {st?.todo && !finished && (
                <div className="small ellipsis todo-line" title={st.todo.next.join("\n")}>
                  <span className="tag">todo</span> {st.todo.left} left · {st.todo.done} done
                  {st.todo.next.length ? <span className="muted"> · next: {st.todo.next.slice(0, 3).join(", ")}</span> : null}
                </div>
              )}
            </div>
          );
        })}
      </div>

      <div className="live-grid">
        <section className="card">
          <h2>Plan</h2>
          {run.summary?.rationale && <p className="muted small">{run.summary.rationale}</p>}
          <ol className="groups">
            {groups.map((g) => (
              <li key={g.id} className={`group s-${g.status}`}>
                <div className="row">
                  <strong>{g.key}. {g.title}</strong>
                  <StatusBadge status={g.status} />
                </div>
                <div className="muted small">{g.objective}</div>
                <div className="small">
                  tools: {g.tools.join(", ")} · steps {g.steps}/{g.budget?.max_steps ?? "?"} · {usd(g.cost_usd)}
                  {g.depends_on?.length ? ` · after ${g.depends_on.join(", ")}` : ""}
                  {g.agent_id ? ` · ${g.agent_id}` : ""}
                </div>
                {g.result?.summary && <div className="small result">{g.result.summary}</div>}
              </li>
            ))}
            {!groups.length && <li className="muted">The orchestrator is planning...</li>}
          </ol>
        </section>

        <section className="card">
          <div className="row">
            <h2>Activity</h2>
            <select aria-label="Agent filter" value={agent ?? ""} onChange={(e) => setAgent(e.target.value || null)}>
              <option value="">all agents</option>
              {agents.map((a) => <option key={a} value={a}>{a}</option>)}
            </select>
          </div>
          <ul className="feed">
            {feed.map((e, i) => (
              <li key={e.id ?? `${e.ts}-${i}`} className={`ev ev-${e.type}`}>
                <span className="muted small">{shortTime(e.ts)}</span> <span className="tag">{e.type}</span>{" "}
                {e.agent_id && <span className="agent">{e.agent_id}</span>} {describeEvent(e)}
              </li>
            ))}
          </ul>
        </section>

        <section className="card">
          <div className="row">
            <h2>L1 working memory</h2>
            <select aria-label="L1 agent" value={selected ?? ""} onChange={(e) => setAgent(e.target.value || null)}>
              {Object.keys(l1).map((a) => <option key={a} value={a}>{a}</option>)}
            </select>
          </div>
          {selected && l1[selected] ? (
            <>
              <div className="muted small">
                query “{l1[selected].payload.query}” · {l1[selected].payload.used_tokens}/{l1[selected].payload.budget_tokens} tokens
              </div>
              <ul className="l1">
                {(l1[selected].payload.items ?? []).map((it: any) => (
                  <li key={it.id}>
                    <Link to={`/memory?l2=${it.id}`}>L2#{it.id}</Link> <span className="tag">{it.via}</span>{" "}
                    <strong>{it.title}</strong> <span className="muted small">conf {Number(it.confidence).toFixed(2)}</span>
                    <div className="small">{it.text}</div>
                  </li>
                ))}
              </ul>
            </>
          ) : (
            <p className="muted small">No memory loaded yet. Agents load L1 from L2 when they meet a new screen.</p>
          )}
        </section>
      </div>

      {question && <InputDialog runId={run.id} question={question} onDone={() => setQuestion(null)} />}

      {showBudget && (
        <div className="modal" role="dialog" aria-label="Budget reached">
          <div className="card">
            <h2>{todoLeft ? "Keep exploring?" : "Budget reached"}</h2>
            {todoLeft ? (
              <>
                <p>
                  This run spent {usd(run.cost_usd)} of its {usd(run.budget_usd, 2)} budget and {todoLeft} menus, tabs and buttons
                  are still unexplored. Raise the budget to explore them, or finish now: the tools are generated from what was
                  learned so far.
                </p>
                {(asked?.next?.length ?? 0) > 0 && <p className="muted small">Next: {asked?.next.join(", ")}</p>}
              </>
            ) : (
              <p>
                This run spent {usd(run.cost_usd)} of its {usd(run.budget_usd, 2)} budget and is paused. Raise the budget and the
                agents continue from where they stopped, with what they learned so far. Or finish with what was learned.
              </p>
            )}
            <div className="row">
              <span className="muted">new budget $</span>
              <input aria-label="New budget" value={newBudget} onChange={(e) => setNewBudget(e.target.value)} size={8} />
              <button className="btn primary" disabled={!(Number(newBudget) > run.cost_usd)} onClick={raise}>Raise and resume</button>
              <button className="btn" onClick={wrapUp}>Finish with what it learned</button>
              <button className="btn" onClick={() => setBudgetDismissed(true)}>Later</button>
              <button className="btn danger" onClick={async () => { await api.post(`/api/runs/${run.id}/control`, { action: "stop" }); load(); }}>Stop run</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
