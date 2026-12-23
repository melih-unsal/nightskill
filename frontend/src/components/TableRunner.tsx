import { useCallback, useEffect, useRef, useState } from "react";
import { api, type Json } from "../api";

export type Tool = {
  name: string; app: string; title: string; kind?: string; description: string; params: Json[]; reads: boolean; untested: string;
};
type Table = { name: string; columns: string[]; rows: number };

export const minutes = (s: number) => {
  const t = Math.max(0, Math.round(s));
  return t >= 60 ? `${Math.floor(t / 60)} min ${t % 60} s` : `${t} s`;
};

/** Rows done, what became of them and the time that is left. */
export function Progress({ run }: { run: Json }) {
  const part = (n: number) => `${run.total ? (100 * n) / run.total : 0}%`;
  return (
    <div className="table-progress">
      <div className="rows-bar" role="progressbar" aria-label="Rows done" aria-valuemin={0} aria-valuemax={run.total} aria-valuenow={run.ran}>
        <span className="done" style={{ width: part(run.done) }} />
        <span className="unsure" style={{ width: part(run.unsure) }} />
        <span className="failed" style={{ width: part(run.failed) }} />
      </div>
      <div className="row small">
        <strong>{run.ran} of {run.total}</strong>
        <span>{run.done} done</span>
        {run.failed > 0 && <span>{run.failed} failed</span>}
        {run.unsure > 0 && <span>{run.unsure} unsure</span>}
        <span className="muted">
          {run.running ? (run.seconds_left != null && run.ran > 1 ? `about ${minutes(run.seconds_left)} left` : "starting") : `took ${minutes(run.seconds)}`}
        </span>
      </div>
    </div>
  );
}

/** Runs a tool once for each row of a CSV or Excel file. */
export default function TableRunner({ tool }: { tool: Tool }) {
  const [table, setTable] = useState<Table | null>(null);
  const [columns, setColumns] = useState<Record<string, string>>({});
  const [fixed, setFixed] = useState<Record<string, string>>({});
  const [plan, setPlan] = useState<Json | null>(null);
  const [run, setRun] = useState<Json | null>(null);
  const [retry, setRetry] = useState(false);
  const [error, setError] = useState("");
  const file = useRef<File | null>(null);

  // A table that runs goes on when the page is closed: show it again.
  useEffect(() => {
    setTable(null); setPlan(null); setRun(null); setError(""); setColumns({}); setFixed({}); setRetry(false);
    api.get<Json[]>("/api/table-runs").then((all) => setRun(all.find((r) => r.running && r.tool === tool.name) ?? null)).catch(() => undefined);
  }, [tool.name]);

  const body = useCallback((more: Json = {}) => ({ table: table?.name, columns, fixed, retry_unsure: retry, ...more }), [table, columns, fixed, retry]);

  useEffect(() => {
    if (!table) return;
    let old = false;
    api.post(`/api/tools/${tool.name}/check-table`, body())
      .then((p) => { if (!old) { setPlan(p); setError(""); } })
      .catch((e) => { if (!old) { setPlan(null); setError((e as Error).message); } });
    return () => { old = true; };
  }, [table, body, tool.name]);

  useEffect(() => {
    if (!run?.running) return;
    const t = setInterval(() => api.get(`/api/table-runs/${run.id}`).then(setRun).catch(() => undefined), 700);
    return () => clearInterval(t);
  }, [run?.id, run?.running]);

  const upload = async (f: File) => {
    file.current = f;
    setRun(null); setPlan(null); setError("");
    const res = await fetch(`/api/tables?name=${encodeURIComponent(f.name)}`, { method: "POST", body: f, headers: { "Content-Type": "application/octet-stream" } });
    const said = await res.json().catch(() => ({ detail: res.statusText }));
    if (!res.ok) { setTable(null); setError(String(said.detail)); return; }
    setTable(said);
    const key = (s: string) => s.toLowerCase().replace(/[\W_]+/g, "");
    setColumns(Object.fromEntries(tool.params.map((p) => [p.name, said.columns.find((c: string) => key(c) === key(p.name)) ?? ""]).filter(([, c]) => c)));
  };

  const start = async (limit: number) => {
    setError("");
    try { setRun(await api.post(`/api/tools/${tool.name}/run-table`, body({ limit }))); } catch (e) { setError((e as Error).message); }
  };
  const again = () => { setRun(null); if (table) setTable({ ...table }); };

  if (run) {
    return (
      <div className="table-run">
        <Progress run={run} />
        {run.running && <p className="small muted ellipsis">{run.last}</p>}
        {run.stopped && <p className="warn">Stopped: {run.stopped}</p>}
        {run.error && <p className="warn">{run.error}</p>}
        {run.trouble?.length > 0 && (
          <ul className="small trouble">
            {run.trouble.map((t: Json) => <li key={t.row}>Row {t.row}, {t.status}: {t.why}</li>)}
          </ul>
        )}
        {run.unsure > 0 && <p className="small">An unsure row may be in the app already. Look there before you run it again.</p>}
        {!run.running && run.save_in && <p className="small">If {run.save_in} does not save by itself, save there now.</p>}
        <div className="row">
          {run.running
            ? <button className="btn danger" disabled={run.stopping} onClick={() => api.post(`/api/table-runs/${run.id}/stop`).then(setRun)}>
                {run.stopping ? "Stopping after this row" : "Stop"}
              </button>
            : <>
                {run.has_result && <a className="btn primary" href={`/api/table-runs/${run.id}/result`} download>Download the table with the results</a>}
                <button className="btn" onClick={again}>{table ? "Back to the table" : "Run a table"}</button>
              </>}
        </div>
      </div>
    );
  }

  return (
    <div className="table-setup">
      <label className="file">
        <span>Table (CSV or Excel)</span>
        <input type="file" accept=".csv,.tsv,.txt,.xlsx,.xlsm" onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} />
      </label>
      {table && (
        <table className="table">
          <thead><tr><th>the tool needs</th><th>column of {table.name}</th><th>or one value for all rows</th></tr></thead>
          <tbody>
            {tool.params.map((p) => (
              <tr key={p.name}>
                <td><code>{p.name}</code>{p.optional ? <span className="muted small"> optional</span> : null}</td>
                <td>
                  <select aria-label={`Column for ${p.name}`} value={columns[p.name] ?? ""}
                    onChange={(e) => setColumns({ ...columns, [p.name]: e.target.value })}>
                    <option value="">none</option>
                    {table.columns.map((c) => <option key={c} value={c}>{c}</option>)}
                  </select>
                </td>
                <td><input aria-label={`Value of ${p.name} for all rows`} disabled={!!columns[p.name]} value={fixed[p.name] ?? ""}
                  onChange={(e) => setFixed({ ...fixed, [p.name]: e.target.value })} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {error && <p className="warn">{error}</p>}
      {plan && (
        <>
          <p>
            {plan.left} of {plan.rows} rows to run.
            {plan.done > 0 && ` ${plan.done} are done already and do not run again.`}
            {plan.bad > 0 && ` ${plan.bad} cannot run, see below.`}
          </p>
          {plan.unsure > 0 && (
            <label className="small"><input type="checkbox" checked={retry} onChange={(e) => setRetry(e.target.checked)} /> Also run
              the {plan.unsure} unsure rows again. They may be in the app already: look there first.</label>
          )}
          <pre className="small"><code>{plan.first.map((f: Json) => `row ${f.row}: ${f.call}`).join("\n")}</code></pre>
          {plan.problems.length > 0 && <ul className="small trouble">{plan.problems.map((b: Json) => <li key={b.row}>Row {b.row}: {b.why}</li>)}</ul>}
          {tool.untested && <p className="small">This tool acts for real ({tool.untested}). Run one row first and look at the result.</p>}
          <div className="row">
            <button className="btn primary" disabled={!plan.left} onClick={() => start(0)}>Run {plan.left} rows</button>
            <button className="btn" disabled={!plan.left} onClick={() => start(1)}>Run one row</button>
          </div>
        </>
      )}
    </div>
  );
}
