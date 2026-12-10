import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, usd, type Run } from "../api";
import StatusBadge from "../components/StatusBadge";
import { useEvents } from "../ws";

type App = { name: string; title: string; kind: string; platform?: string | null; goal: string };

export default function Runs() {
  const [runs, setRuns] = useState<Run[]>([]);
  const [apps, setApps] = useState<App[]>([]);
  const [app, setApp] = useState("calculator");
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
    api.get<App[]>("/api/apps").then(setApps).catch(() => undefined);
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
              <option key={a.name} value={a.name}>
                {a.title} ({a.name}){a.kind === "web" ? " · web" : ` · ${a.platform ?? "linux"}`}
              </option>
            ))}
          </select>
          <input aria-label="Budget USD" placeholder="budget $ (default)" value={budget} onChange={(e) => setBudget(e.target.value)} size={14} />
          <button className="btn primary" onClick={start}>
            Start learning
          </button>
        </div>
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
              <tr><td colSpan={6} className="muted">No runs yet. Start one above, or run <code>nightskill learn calculator</code>.</td></tr>
            )}
          </tbody>
        </table>
      </section>
    </div>
  );
}
