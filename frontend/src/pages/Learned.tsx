import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api, type Json } from "../api";
import Markdown from "../components/Markdown";
import Mermaid from "../components/Mermaid";
import StatusBadge from "../components/StatusBadge";

const clean = (s: string) => s.replace(/["[\]{}()<>|#;`]/g, " ").slice(0, 40).trim() || "?";

export function graphToMermaid(graph: Json, max = 60): string {
  const states: Json[] = (graph.states ?? []).slice().sort((a: Json, b: Json) => b.visits - a.visits).slice(0, max);
  const ids = new Map(states.map((s, i) => [s.id, `s${i}`]));
  const lines = ["flowchart LR"];
  for (const s of states) lines.push(`  ${ids.get(s.id)}["${clean(s.name || s.window || s.id)}"]`);
  let k = 0;
  const danger: number[] = [];
  for (const e of graph.edges ?? []) {
    const a = ids.get(e.from);
    if (!a) continue;
    if (e.dangerous) {
      const d = `d${k}`;
      lines.push(`  ${a} -. "${clean(e.description || "danger")}" .-> ${d}(("⚠"))`);
      danger.push(k++);
      continue;
    }
    const b = ids.get(e.to);
    if (!b || a === b) continue;
    lines.push(`  ${a} -- "${clean(e.description || e.action?.kind || "")}" --> ${b}`);
  }
  for (const d of danger) lines.push(`  style d${d} fill:#7f1d1d,stroke:#ef4444,color:#fff`);
  return lines.join("\n");
}

export default function Learned() {
  const { app } = useParams();
  const nav = useNavigate();
  const [apps, setApps] = useState<Json[]>([]);
  const [graph, setGraph] = useState<Json | null>(null);
  const [skills, setSkills] = useState<Json[]>([]);
  const [outputs, setOutputs] = useState<Json | null>(null);
  const [tab, setTab] = useState<"report" | "graph" | "skills" | "server">("skills");
  const [file, setFile] = useState<{ path: string; text: string } | null>(null);
  const [install, setInstall] = useState<Json | null>(null);

  useEffect(() => {
    api.get<Json[]>("/api/apps").then((a) => {
      setApps(a);
      if (!app && a[0]) nav(`/learned/${a[0].name}`, { replace: true });
    }).catch(() => undefined);
  }, [app, nav]);

  useEffect(() => {
    if (!app) return;
    setFile(null);
    setInstall(null);
    api.get(`/api/apps/${app}/graph`).then(setGraph).catch(() => setGraph(null));
    api.get<Json[]>(`/api/apps/${app}/skills`).then(setSkills).catch(() => setSkills([]));
    api.get(`/api/apps/${app}/outputs`).then(setOutputs).catch(() => setOutputs(null));
  }, [app]);

  const chart = useMemo(() => (graph && graph.states?.length ? graphToMermaid(graph) : ""), [graph]);
  const openFile = async (path: string) => setFile({ path, text: (await api.get(`/api/apps/${app}/file?path=${encodeURIComponent(path)}`)).text });

  return (
    <div className="page">
      <div className="row card">
        <h1>Learned</h1>
        <select aria-label="App" value={app ?? ""} onChange={(e) => nav(`/learned/${e.target.value}`)}>
          {apps.map((a) => <option key={a.name} value={a.name}>{a.title} ({a.name})</option>)}
        </select>
        <span className="muted small">
          {graph ? `${graph.states?.length ?? 0} screens, ${graph.edges?.length ?? 0} transitions` : ""} · {skills.filter((s) => s.status === "verified").length} verified tools
        </span>
        <button
          className="btn primary"
          disabled={!outputs?.exists}
          title="Copy the verified skills to ~/.claude/skills. Only happens when you press this."
          onClick={async () => confirm("Copy the verified skills of this app into your Claude Code skills folder?") && setInstall(await api.post(`/api/apps/${app}/install-skills`))}
        >
          Install skills into Claude Code
        </button>
      </div>
      {install && (
        <div className="card small">
          {install.error ? <>Could not install from the server: {install.error}. {install.hint}</> : <>Installed: {install.installed.join(", ") || "nothing"} into {install.target}</>}
        </div>
      )}

      <div className="tabs" role="tablist">
        {(["skills", "graph", "report", "server"] as const).map((t) => (
          <button key={t} role="tab" aria-selected={tab === t} className={tab === t ? "active" : ""} onClick={() => setTab(t)}>{t}</button>
        ))}
      </div>

      {tab === "skills" && (
        <section className="card">
          <table className="table">
            <thead><tr><th>tool / skill</th><th>status</th><th>description</th><th>params</th><th>evidence</th><th>why</th></tr></thead>
            <tbody>
              {skills.map((s) => (
                <tr key={s.id}>
                  <td><code>{s.name}</code></td>
                  <td><StatusBadge status={s.status} /></td>
                  <td>{s.description}</td>
                  <td className="small">{(s.spec?.params ?? []).map((p: Json) => `${p.name}: ${p.type}`).join(", ")}</td>
                  <td className="small">{(s.spec?.evidence ?? []).map((e: number) => <a key={e} href={`/memory?l2=${e}`}>L2#{e} </a>)}</td>
                  <td className="small muted">{s.reason}</td>
                </tr>
              ))}
              {!skills.length && <tr><td colSpan={6} className="muted">Nothing generated for this app yet.</td></tr>}
            </tbody>
          </table>
          {outputs?.exists && (
            <>
              <h3>Files in {outputs.path}</h3>
              <ul className="files">
                {outputs.files.map((f: string) => <li key={f}><button className="link" onClick={() => openFile(f)}>{f}</button></li>)}
              </ul>
              {file && (
                <div className="card inner">
                  <h4>{file.path}</h4>
                  {file.path.endsWith(".md") ? <Markdown text={file.text} /> : <pre><code>{file.text}</code></pre>}
                </div>
              )}
            </>
          )}
        </section>
      )}
      {tab === "graph" && (
        <section className="card">
          {chart ? <Mermaid chart={chart} /> : <p className="muted">No app graph yet.</p>}
          <p className="muted small">Each node is a distinct screen (by structure hash). Dashed red arrows are actions the agents marked as dangerous and never take.</p>
        </section>
      )}
      {tab === "report" && <section className="card">{outputs?.report ? <Markdown text={outputs.report} /> : <p className="muted">No report yet.</p>}</section>}
      {tab === "server" && <section className="card">{outputs?.server ? <pre><code>{outputs.server}</code></pre> : <p className="muted">No MCP server yet.</p>}</section>}
    </div>
  );
}
