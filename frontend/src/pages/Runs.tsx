import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, usd, type Run } from "../api";
import AppFinder, { type ReadyApp } from "../components/AppFinder";
import StatusBadge from "../components/StatusBadge";
import { useEvents } from "../ws";

export default function Runs() {
  const [runs, setRuns] = useState<Run[]>([]);
  const [app, setApp] = useState<ReadyApp | null>(null);
  const [defaultBudget, setDefaultBudget] = useState<number | null>(null);
  const [budget, setBudget] = useState("");
  const [targets, setTargets] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [overview, setOverview] = useState<Record<string, number>>({});
  const nav = useNavigate();

  const load = useCallback(() => {
    api.get<Run[]>("/api/runs").then(setRuns).catch((e) => setError(String(e.message ?? e)));
    api.get("/api/overview").then(setOverview).catch(() => undefined);
  }, []);
  useEffect(() => {
    load();
    api.get<{ settings: { max_run_usd?: number } }>("/api/settings")
      .then((d) => setDefaultBudget(d.settings?.max_run_usd ?? null))
      .catch(() => undefined);
  }, [load]);
  useEvents(null, (e) => {
    if (["run_status", "run_created", "cost"].includes(e.type)) load();
  });

  const start = async () => {
    if (!app) return;
    setError(null);
    try {
      const wanted = parseTargets(targets);
      const run = await api.post<Run>("/api/runs", {
        app: app.name, budget_usd: budget ? Number(budget) : null, ...(wanted.length ? { targets: wanted } : {}),
      });
      nav(`/live/${run.id}`);
    } catch (e: any) {
      setError(e.message);
    }
  };

  return (
    <div className="page">
      <section className="hero card">
        <div>
          <h1>Learn an app overnight</h1>
          <p className="muted">
            Say which app: agents explore it in a sandbox desktop, remember what they learn, and turn it into verified Agent Skills and an MCP server.
          </p>
        </div>
        <AppFinder onReady={setApp} />
        {app && (
          <div className="start">
            <span>Learn <strong>{app.title}</strong></span>
            <input aria-label="Budget USD" placeholder={defaultBudget != null ? `budget $${defaultBudget.toFixed(2)} (default)` : "budget $ (default)"} value={budget} onChange={(e) => setBudget(e.target.value)} size={14} />
            <button className="btn primary" onClick={start}>Start learning</button>
            <label className="targets">
              <span>What should it learn? <span className="muted">(optional)</span></span>
              <textarea aria-label="Tasks to learn" rows={3} value={targets} onChange={(e) => setTargets(e.target.value)}
                placeholder={"One task per line, for example:\nexport the image as PNG\nscale the image\nLeave it empty to learn the whole app."} />
              <span className="muted">The run learns only these tasks and stops when every one is reached.</span>
            </label>
          </div>
        )}
        {error && <p className="error">{error}</p>}
      </section>

      <section className="stats">
        {[["runs", "runs"], ["l3", "L3 raw memories"], ["l2", "L2 inferences"], ["verified_skills", "verified skills"]].map(([k, label]) => (
          <div className="stat card" key={k}>
            <div className="value">{overview[k] ?? 0}</div>
            <div className="muted">{label}</div>
          </div>
        ))}
      </section>

      <section className="card">
        <h2>Runs</h2>
        <table className="table">
          <thead>
            <tr><th>run</th><th>app</th><th>status</th><th>cost / budget</th><th>started</th><th /></tr>
          </thead>
          <tbody>
            {runs.map((r) => (
              <tr key={r.id}>
                <td><Link to={`/live/${r.id}`}>{r.id}</Link></td>
                <td>{r.app}</td>
                <td><StatusBadge status={r.status} /> {r.pause_reason && <span className="muted small">{r.pause_reason}</span>}</td>
                <td>{usd(r.cost_usd)} / {usd(r.budget_usd, 2)}</td>
                <td className="muted">{new Date(r.created_at).toLocaleString()}</td>
                <td className="links">
                  <Link to={`/timeline/${r.id}`}>replay</Link> <Link to={`/learned/${r.app}`}>learned</Link> <Link to={`/cost?run=${r.id}`}>cost</Link>
                </td>
              </tr>
            ))}
            {!runs.length && (
              <tr><td colSpan={6} className="muted">No runs yet. Type an app above, or run <code>nightskill learn calculator</code>.</td></tr>
            )}
          </tbody>
        </table>
      </section>
    </div>
  );
}

/** The tasks typed into the targets field: one per line (or separated by ";"), list marks and blank lines left out. */
export function parseTargets(text: string): string[] {
  const seen = new Set<string>();
  const out: string[] = [];
  for (const line of text.split(/[\n;]/)) {
    const t = line.replace(/^\s*(?:[-*]|\d+[.)])\s*/, "").trim();
    if (t && !seen.has(t.toLowerCase())) {
      seen.add(t.toLowerCase());
      out.push(t);
    }
  }
  return out;
}
