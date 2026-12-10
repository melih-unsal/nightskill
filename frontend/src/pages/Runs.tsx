import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, usd, type Run } from "../api";
import StatusBadge from "../components/StatusBadge";
import { useEvents } from "../ws";

type App = { name: string; title: string; kind: string; platform?: string | null; goal: string; available?: boolean; reason?: string };

export default function Runs() {
  const [runs, setRuns] = useState<Run[]>([]);
  const [apps, setApps] = useState<App[]>([]);
  const [app, setApp] = useState("calculator");
  const [defaultBudget, setDefaultBudget] = useState<number | null>(null);
  const [budget, setBudget] = useState("");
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
    api.get<App[]>("/api/apps")
      .then((list) => {
        setApps(list);
        // Start on an app that can really run in the sandbox.
        setApp((cur) => (list.find((a) => a.name === cur)?.available === false ? list.find((a) => a.available !== false)?.name ?? cur : cur));
      })
      .catch(() => undefined);
  }, [load]);
  useEvents(null, (e) => {
    if (["run_status", "run_created", "cost"].includes(e.type)) load();
  });

  const start = async () => {
    setError(null);
    try {
      const run = await api.post<Run>("/api/runs", { app, budget_usd: budget ? Number(budget) : null });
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
            Agents explore the app in a sandbox desktop, remember what they learn, and turn it into verified Agent Skills and an MCP server.
          </p>
        </div>
        <div className="start">
          <select aria-label="App" value={app} onChange={(e) => setApp(e.target.value)}>
            {apps.map((a) => (
              <option key={a.name} value={a.name} disabled={a.available === false} title={a.reason || undefined}>
                {a.title} ({a.name}){a.kind === "web" ? " · web" : ` · ${a.platform ?? "linux"}`}
                {a.available === false ? " · not available" : ""}
              </option>
            ))}
          </select>
          <input aria-label="Budget USD" placeholder={defaultBudget != null ? `budget $${defaultBudget.toFixed(2)} (default)` : "budget $ (default)"} value={budget} onChange={(e) => setBudget(e.target.value)} size={14} />
          <button className="btn primary" onClick={start} disabled={apps.find((a) => a.name === app)?.available === false}>
            Start learning
          </button>
        </div>
        {error && <p className="error">{error}</p>}
        {apps.some((a) => a.available === false) && (
          <details className="muted small unavailable">
            <summary>{apps.filter((a) => a.available === false).length} app(s) cannot run in the current sandbox</summary>
            <ul>
              {apps.filter((a) => a.available === false).map((a) => (
                <li key={a.name}><strong>{a.name}</strong>: {a.reason}</li>
              ))}
            </ul>
          </details>
        )}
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
              <tr><td colSpan={6} className="muted">No runs yet. Start one above, or run <code>nightskill learn calculator</code>.</td></tr>
            )}
          </tbody>
        </table>
      </section>
    </div>
  );
}
