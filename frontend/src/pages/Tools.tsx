import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api, type Json } from "../api";
import ConnectAgents from "../components/ConnectAgents";
import TableRunner, { type Tool } from "../components/TableRunner";

function Once({ tool }: { tool: Tool }) {
  const [values, setValues] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [said, setSaid] = useState<Json | null>(null);
  useEffect(() => { setValues({}); setSaid(null); }, [tool.name]);
  const run = async () => {
    setBusy(true); setSaid(null);
    try { setSaid(await api.post(`/api/tools/${tool.name}/call`, { params: values })); } catch (e) { setSaid({ error: (e as Error).message }); }
    setBusy(false);
  };
  return (
    <form onSubmit={(e) => { e.preventDefault(); run(); }}>
      {tool.params.map((p) => (
        <label key={p.name} className="field">
          <span><code>{p.name}</code>{p.optional ? <span className="muted small"> optional</span> : null}</span>
          {p.options?.length
            ? <select value={values[p.name] ?? ""} onChange={(e) => setValues({ ...values, [p.name]: e.target.value })}>
                <option value="">{p.optional ? "as it is" : "choose"}</option>
                {p.options.map((o: string) => <option key={o} value={o}>{o}</option>)}
              </select>
            : <input value={values[p.name] ?? ""} placeholder={p.description} onChange={(e) => setValues({ ...values, [p.name]: e.target.value })} />}
        </label>
      ))}
      <button className="btn primary" disabled={busy}>{busy ? "Running..." : "Run"}</button>
      {busy && <div className="rows-bar wait" role="progressbar" aria-label="Running" />}
      {said && (said.error ? <p className="warn" role="status">{said.error}</p> : <pre role="status"><code>{said.result || "done"}</code></pre>)}
    </form>
  );
}

/** The learned tools of this computer: run one, run one for a table, or give an app to a coding agent. No model is asked. */
export default function Tools() {
  const { name } = useParams();
  const nav = useNavigate();
  const [tools, setTools] = useState<Tool[] | null>(null);
  const [error, setError] = useState("");
  const [find, setFind] = useState("");
  const [tab, setTab] = useState<"once" | "table">("once");

  useEffect(() => { api.get<Tool[]>("/api/tools").then(setTools).catch((e) => { setTools([]); setError((e as Error).message); }); }, []);
  const apps = useMemo(() => {
    const words = find.toLowerCase().split(/\s+/).filter(Boolean);
    const out = new Map<string, Tool[]>();
    for (const t of tools ?? []) {
      const text = `${t.name} ${t.title} ${t.description}`.toLowerCase();
      if (words.every((w) => text.includes(w))) out.set(t.app, [...(out.get(t.app) ?? []), t]);
    }
    return [...out.values()];
  }, [tools, find]);
  const tool = tools?.find((t) => t.name === name) ?? null;

  if (tools && !tools.length) {
    return (
      <div className="page"><section className="card"><h1>Tools</h1>
        {error ? <p className="warn">{error}</p> : <p>No app was learned here yet. Learn one on the Runs page, or install one: <code>nightskill hub list</code></p>}
      </section></div>
    );
  }
  return (
    <div className="page tools">
      <aside className="card">
        <input aria-label="Find a tool" placeholder="Find a tool" value={find} onChange={(e) => setFind(e.target.value)} />
        {apps.map((list) => (
          <details key={list[0].app} open={!!find || apps.length < 4 || list.some((t) => t.name === name)}>
            <summary>{list[0].title} <span className="muted small">{list.length}</span></summary>
            {list.map((t) => (
              <button key={t.name} className={`tool ${t.name === name ? "active" : ""}`} onClick={() => nav(`/tools/${t.name}`)}>{t.name}</button>
            ))}
          </details>
        ))}
      </aside>
      {tool ? (
        <section className="card">
          <h1>{tool.name}</h1>
          <p>{tool.description}</p>
          <ConnectAgents app={tool.app} title={tool.title} />
          <div className="tabs" role="tablist">
            <button role="tab" aria-selected={tab === "once"} className={tab === "once" ? "active" : ""} onClick={() => setTab("once")}>Run once</button>
            <button role="tab" aria-selected={tab === "table"} className={tab === "table" ? "active" : ""} onClick={() => setTab("table")}>Run for a table</button>
          </div>
          {tab === "once" ? <Once tool={tool} /> : <TableRunner tool={tool} />}
        </section>
      ) : (
        <section className="card"><h1>Tools</h1><p>Choose a tool. It runs in the app itself and asks no model, so it costs nothing.</p></section>
      )}
    </div>
  );
}
