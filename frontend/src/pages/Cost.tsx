import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, usd, type Json } from "../api";
import { useEvents } from "../ws";

function Breakdown({ title, rows }: { title: string; rows: Json[] }) {
  const max = Math.max(1e-9, ...rows.map((r) => Number(r.cost_usd ?? 0)));
  return (
    <section className="card">
      <h2>{title}</h2>
      <table className="table">
        <thead><tr><th /><th>calls</th><th>input</th><th>output</th><th>cache read</th><th>cost</th></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={String(r.key)}>
              <td>{String(r.key ?? "-")}</td><td>{r.calls}</td><td>{r.input_tokens}</td><td>{r.output_tokens}</td><td>{r.cache_read_tokens}</td>
              <td className="barcell"><div className="bar" style={{ width: `${(Number(r.cost_usd) / max) * 100}%` }} />{usd(r.cost_usd, 5)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

export default function Cost() {
  const [params, setParams] = useSearchParams();
  const run = params.get("run") ?? "";
  const [data, setData] = useState<Json | null>(null);
  const [lf, setLf] = useState<Json | null>(null);
  const load = () => api.get(`/api/cost${run ? `?run_id=${run}` : ""}`).then(setData).catch(() => undefined);
  useEffect(() => {
    load();
    setLf(null);
    if (run) api.get(`/api/runs/${run}/cost/langfuse`).then(setLf).catch(() => undefined);
  }, [run]); // eslint-disable-line react-hooks/exhaustive-deps
  useEvents(run || null, (e) => e.type === "cost" && load());
  if (!data) return <div className="page"><p className="muted">Loading...</p></div>;
  return (
    <div className="page">
      <div className="row card">
        <h1>Cost</h1>
        <input aria-label="Run" placeholder="all runs, or a run id" value={run} onChange={(e) => setParams(e.target.value ? { run: e.target.value } : {})} size={30} />
        <a href={data.langfuse_url} target="_blank" rel="noreferrer">open Langfuse</a>
      </div>
      <section className="stats">
        <div className="stat card"><div className="value">{usd(data.total_usd)}</div><div className="muted">{run ? "this run" : "all runs"}</div></div>
        <div className="stat card"><div className="value">{data.calls}</div><div className="muted">model calls</div></div>
        <div className="stat card"><div className="value">{data.vision_calls}</div><div className="muted">vision calls</div></div>
        <div className="stat card"><div className="value">{usd(data.all_time_usd, 3)}</div><div className="muted">all time, cap {usd(data.global_max_usd, 2)}</div></div>
      </section>
      {lf && (
        <section className="card small">
          Langfuse cross-check: local {usd(lf.local_usd, 5)} vs Langfuse {lf.langfuse?.total_usd != null ? usd(lf.langfuse.total_usd, 5) : "n/a"}
          {lf.langfuse?.generations != null && ` in ${lf.langfuse.generations} generations`} · <a href={lf.session_url} target="_blank" rel="noreferrer">session in Langfuse</a>
        </section>
      )}
      <div className="grid2">
        <Breakdown title="By model" rows={data.by_model} />
        <Breakdown title="By role" rows={data.by_role} />
        <Breakdown title="By agent" rows={data.by_agent} />
        <Breakdown title="By task group" rows={data.by_group} />
      </div>
      {!run && <Breakdown title="By run" rows={data.by_run} />}
      <section className="card">
        <h2>Latest calls</h2>
        <table className="table">
          <thead><tr><th>time</th><th>run</th><th>role</th><th>agent</th><th>model</th><th>in/out</th><th>cost</th><th>trace</th></tr></thead>
          <tbody>
            {data.entries.map((e: Json) => (
              <tr key={e.id}>
                <td className="small">{new Date(e.ts).toLocaleTimeString()}</td>
                <td className="small">{e.run_id ? <Link to={`/cost?run=${e.run_id}`}>{e.run_id}</Link> : "-"}</td>
                <td>{e.role}{e.vision ? " 👁" : ""}</td><td className="small">{e.agent_id}</td><td className="small">{e.alias} <span className="muted">{e.model_id}</span></td>
                <td className="small">{e.input_tokens}/{e.output_tokens}</td><td>{usd(e.cost_usd, 6)}</td>
                <td>{e.trace_url ? <a href={e.trace_url} target="_blank" rel="noreferrer">trace</a> : "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
