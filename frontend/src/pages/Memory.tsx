import { useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, fileUrl, type Json } from "../api";
import Mermaid from "../components/Mermaid";
import StatusBadge from "../components/StatusBadge";

const DIAGRAM = `flowchart LR
  L3[(L3 raw<br/>actions, screens, screenshots)] -- dreaming jobs --> L2[(L2 inferences<br/>pgvector + markdown mirror)]
  L2 -- vector + ripgrep<br/>token budget --> L1[[L1 working memory<br/>per agent]]
  L2 -- thresholds + approval --> L0{{L0 rules<br/>always in the prompt}}
  L0 --> P[agent prompt]
  L1 --> P`;

type Tab = "L0" | "L1" | "L2" | "L3";

function L0Panel() {
  const [items, setItems] = useState<Json[]>([]);
  const [editing, setEditing] = useState<number | null>(null);
  const [text, setText] = useState("");
  const load = useCallback(() => api.get<Json[]>("/api/memory/l0").then(setItems).catch(() => undefined), []);
  useEffect(() => { load(); }, [load]);
  const set = async (id: number, status: string, newText?: string) => {
    await api.post(`/api/memory/l0/${id}`, { status, text: newText });
    setEditing(null);
    load();
  };
  return (
    <div>
      <div className="row">
        <p className="muted small">L0 holds short rules that every agent sees in its prompt. Candidates come from L2 items seen often with high confidence.</p>
        <button className="btn" onClick={() => api.post("/api/memory/promote").then(() => setTimeout(load, 3000))}>Run promotion now</button>
      </div>
      <table className="table">
        <thead><tr><th>id</th><th>status</th><th>scope</th><th>text</th><th>conf</th><th>seen</th><th>from</th><th /></tr></thead>
        <tbody>
          {items.map((i) => (
            <tr key={i.id}>
              <td>{i.id}</td>
              <td><StatusBadge status={i.status} /> <span className="muted small">{i.approved_by}</span></td>
              <td>{i.scope}</td>
              <td>
                {editing === i.id ? (
                  <textarea aria-label="L0 text" value={text} onChange={(e) => setText(e.target.value)} rows={2} cols={60} />
                ) : i.text}
              </td>
              <td>{Number(i.confidence).toFixed(2)}</td>
              <td>{i.occurrences}</td>
              <td className="small">{(i.source_l2 ?? []).map((s: number) => <Link key={s} to={`/memory?l2=${s}`}>L2#{s} </Link>)}</td>
              <td className="links">
                {editing === i.id ? (
                  <button className="btn small" onClick={() => set(i.id, i.status === "candidate" ? "approved" : i.status, text)}>save</button>
                ) : (
                  <button className="btn small" onClick={() => { setEditing(i.id); setText(i.text); }}>edit</button>
                )}
                {i.status !== "approved" && <button className="btn small primary" onClick={() => set(i.id, "approved")}>approve</button>}
                {i.status === "approved" && <button className="btn small" onClick={() => set(i.id, "demoted")}>demote</button>}
                {i.status === "candidate" && <button className="btn small danger" onClick={() => set(i.id, "rejected")}>reject</button>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function L1Panel() {
  const [q, setQ] = useState("");
  const [app, setApp] = useState("");
  const [mode, setMode] = useState<"search" | "grep">("search");
  const [hits, setHits] = useState<Json[]>([]);
  const run = async () => {
    const params = new URLSearchParams(mode === "search" ? { q } : { pattern: q });
    if (app) params.set("app", app);
    setHits(await api.get(`/api/memory/${mode}?${params}`));
  };
  return (
    <div>
      <p className="muted small">L1 is built per agent from L2 by vector search plus exact ripgrep search, packed into a token budget. Try the same retrieval here.</p>
      <div className="row">
        <select aria-label="Mode" value={mode} onChange={(e) => setMode(e.target.value as "search")}>
          <option value="search">vector search</option>
          <option value="grep">ripgrep</option>
        </select>
        <input aria-label="Query" placeholder="query or pattern" value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === "Enter" && run()} size={40} />
        <input aria-label="App" placeholder="app (optional)" value={app} onChange={(e) => setApp(e.target.value)} size={14} />
        <button className="btn primary" onClick={run}>Search</button>
      </div>
      <ul className="l1">
        {hits.map((h) => (
          <li key={h.id}>
            <Link to={`/memory?l2=${h.id}`}>L2#{h.id}</Link> <span className="tag">{h.via}</span> <strong>{h.title}</strong>{" "}
            <span className="muted small">score {Number(h.score).toFixed(2)} · conf {Number(h.confidence).toFixed(2)}</span>
            <div className="small">{h.text}</div>
          </li>
        ))}
      </ul>
    </div>
  );
}

function L2Detail({ id }: { id: number }) {
  const [item, setItem] = useState<Json | null>(null);
  useEffect(() => { api.get(`/api/memory/l2/${id}`).then(setItem).catch(() => setItem(null)); }, [id]);
  if (!item) return <p className="muted">Loading L2#{id}...</p>;
  return (
    <div className="card inner">
      <h3>L2#{item.id} {item.title} <span className="tag">{item.kind}</span></h3>
      <p>{item.text}</p>
      <p className="muted small">
        app {item.app ?? "cross-app"} · confidence {Number(item.confidence).toFixed(2)} · support {item.support} · confirmed {item.confirm_count} · used {item.use_count} · mirror {item.mirror_path}
      </p>
      <h4>Evidence (L3)</h4>
      <ul className="sources">
        {(item.sources ?? []).map((s: Json) => (
          <li key={s.id}>
            <span className="tag">L3#{s.id} {s.kind}</span> <span className="small">{s.text.slice(0, 300)}</span>
            {s.screenshot && <a href={fileUrl(s.screenshot)} target="_blank" rel="noreferrer"><img className="thumb" src={fileUrl(s.screenshot)} alt="" /></a>}
          </li>
        ))}
      </ul>
    </div>
  );
}

function L2Panel({ open }: { open: number | null }) {
  const [items, setItems] = useState<Json[]>([]);
  const [app, setApp] = useState("");
  const [sel, setSel] = useState<number | null>(open);
  useEffect(() => { api.get<Json[]>(`/api/memory/l2${app ? `?app=${app}` : ""}`).then(setItems).catch(() => undefined); }, [app]);
  useEffect(() => setSel(open), [open]);
  return (
    <div>
      <div className="row">
        <input aria-label="App filter" placeholder="filter by app" value={app} onChange={(e) => setApp(e.target.value)} />
        <button className="btn" onClick={() => api.post("/api/memory/consolidate")}>Run a dreaming job</button>
      </div>
      {sel !== null && <L2Detail id={sel} />}
      <table className="table">
        <thead><tr><th>id</th><th>app</th><th>kind</th><th>title</th><th>conf</th><th>support</th><th>used</th></tr></thead>
        <tbody>
          {items.map((i) => (
            <tr key={i.id} className={sel === i.id ? "selected" : ""} onClick={() => setSel(i.id)}>
              <td>{i.id}</td><td>{i.app ?? "*"}</td><td>{i.kind}</td><td><strong>{i.title}</strong><div className="small muted">{i.text.slice(0, 160)}</div></td>
              <td>{Number(i.confidence).toFixed(2)}</td><td>{i.support}</td><td>{i.use_count}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function L3Panel() {
  const [items, setItems] = useState<Json[]>([]);
  const [run, setRun] = useState("");
  useEffect(() => { api.get<Json[]>(`/api/memory/l3${run ? `?run_id=${run}` : ""}`).then(setItems).catch(() => undefined); }, [run]);
  return (
    <div>
      <input aria-label="Run filter" placeholder="filter by run id" value={run} onChange={(e) => setRun(e.target.value)} />
      <table className="table">
        <thead><tr><th>id</th><th>run</th><th>agent</th><th>kind</th><th>text</th><th>dreamt</th><th /></tr></thead>
        <tbody>
          {items.map((i) => (
            <tr key={i.id}>
              <td>{i.id}</td><td className="small">{i.run_id}</td><td className="small">{i.agent_id}</td><td>{i.kind}</td>
              <td className="small pre">{i.text.slice(0, 400)}</td><td>{i.consolidated ? "yes" : "no"}</td>
              <td>{i.screenshot && <a href={fileUrl(i.screenshot)} target="_blank" rel="noreferrer"><img className="thumb" src={fileUrl(i.screenshot)} alt="" /></a>}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function Memory() {
  const [params] = useSearchParams();
  const l2 = params.get("l2");
  const [tab, setTab] = useState<Tab>(l2 ? "L2" : "L0");
  useEffect(() => { if (l2) setTab("L2"); }, [l2]);
  return (
    <div className="page">
      <section className="card">
        <h1>Memory</h1>
        <Mermaid chart={DIAGRAM} />
      </section>
      <div className="tabs" role="tablist">
        {(["L0", "L1", "L2", "L3"] as Tab[]).map((t) => (
          <button key={t} role="tab" aria-selected={tab === t} className={tab === t ? "active" : ""} onClick={() => setTab(t)}>{t}</button>
        ))}
      </div>
      <section className="card">
        {tab === "L0" && <L0Panel />}
        {tab === "L1" && <L1Panel />}
        {tab === "L2" && <L2Panel open={l2 ? Number(l2) : null} />}
        {tab === "L3" && <L3Panel />}
      </section>
    </div>
  );
}
