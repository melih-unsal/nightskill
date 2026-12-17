import { useEffect, useState } from "react";
import { api, type Json } from "../api";

const TIERS = ["SMALL", "MEDIUM", "LARGE"];

export default function Settings() {
  const [data, setData] = useState<Json | null>(null);
  const [values, setValues] = useState<Json>({});
  const [roles, setRoles] = useState<Record<string, string>>({});
  const [saved, setSaved] = useState<string | null>(null);
  const [switched, setSwitched] = useState<{ key: string; text: string } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = () => api.get("/api/settings").then((d) => {
    setData(d);
    setValues(d.settings);
    setRoles(Object.fromEntries(d.roles.map((r: Json) => [r.role, r.configured])));
  });
  useEffect(() => { load().catch((e) => setError(e.message)); }, []);
  if (!data) return <div className="page"><p className="muted">{error ?? "Loading..."}</p></div>;

  const aliases = data.providers.flatMap((p: Json) => TIERS.map((t) => `${p.name.toUpperCase()}.${t}`));
  const save = async () => {
    setError(null);
    try {
      const d = await api.put("/api/settings", { settings: values, roles });
      setData(d);
      setSaved("Saved. New runs use these values.");
      setTimeout(() => setSaved(null), 4000);
    } catch (e: any) {
      setError(e.message);
    }
  };

  // A switch saves on change: there is no Save button next to it.
  const setSetting = (key: string, value: unknown, note: string) => {
    setValues({ ...values, [key]: value });
    api.put("/api/settings", { settings: { [key]: value } })
      .then((d) => { setData(d); setSwitched({ key, text: note }); setTimeout(() => setSwitched(null), 4000); })
      .catch((err) => setError(err.message));
  };
  const toggle = (key: string, label: string, text: string) => (
    <label className="row">
      <input type="checkbox" aria-label={label} checked={Boolean(values[key])}
        onChange={(e) => setSetting(key, e.target.checked, e.target.checked ? "On." : "Off.")} />
      <span>{text}</span>
      {switched?.key === key && <span className="ok small">{switched.text}</span>}
    </label>
  );

  return (
    <div className="page">
      <section className="card">
        <h1>Model providers</h1>
        <table className="table">
          <thead><tr><th>provider</th><th>status</th><th>SMALL</th><th>MEDIUM</th><th>LARGE</th></tr></thead>
          <tbody>
            {data.providers.map((p: Json) => (
              <tr key={p.name}>
                <td><strong>{p.name}</strong> <span className="muted small">{p.kind}</span></td>
                <td><span className={`dot ${p.enabled ? "ok" : "bad"}`} /> {p.enabled ? "enabled" : "disabled"} <span className="muted small">{p.reason}</span></td>
                {TIERS.map((t) => <td key={t} className="small"><code>{p.tiers[t]}</code></td>)}
              </tr>
            ))}
          </tbody>
        </table>
        <p className="muted small">Disabled providers never crash a run: a role that asks for one falls back to an enabled provider with the same tier, and the fallback is logged.</p>
      </section>

      <section className="card">
        <h2>Model per role</h2>
        <table className="table">
          <thead><tr><th>role</th><th>model alias</th><th>resolves to</th><th>params</th></tr></thead>
          <tbody>
            {data.roles.map((r: Json) => (
              <tr key={r.role}>
                <td>{r.role}</td>
                <td>
                  <select aria-label={`model for ${r.role}`} value={roles[r.role] ?? r.configured} onChange={(e) => setRoles({ ...roles, [r.role]: e.target.value })}>
                    {aliases.map((a: string) => <option key={a} value={a}>{a}</option>)}
                  </select>
                </td>
                <td className="small">{r.error ? <span className="error">{r.error}</span> : <><code>{r.model_id}</code>{r.fallback_from && <span className="warn"> fallback from {r.fallback_from}</span>}</>}</td>
                <td className="small muted">{Object.entries(r.params ?? {}).map(([k, v]) => `${k}=${v}`).join(" ")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="card">
        <h2>Limits and memory thresholds</h2>
        <div className="form">
          {Object.entries(values).filter(([, v]) => typeof v === "number").map(([k, v]) => (
            <label key={k}>
              <span>{k}</span>
              <input type="number" step="any" value={String(v)} onChange={(e) => setValues({ ...values, [k]: Number(e.target.value) })} />
            </label>
          ))}
        </div>
        <div className="row">
          <button className="btn primary" onClick={save}>Save</button>
          {saved && <span className="ok">{saved}</span>}
          {error && <span className="error">{error}</span>}
        </div>
      </section>

      <section className="card">
        <h2>Browser</h2>
        <label className="row">
          <span>Move the mouse like a person</span>
          <select aria-label="move the mouse like a person" value={String(values.human_mouse ?? "auto")}
            onChange={(e) => setSetting("human_mouse", e.target.value, e.target.value)}>
            <option value="auto">auto: where the site watches the mouse</option>
            <option value="always">always</option>
            <option value="off">off</option>
          </select>
          {switched?.key === "human_mouse" && <span className="ok small">{switched.text}</span>}
        </label>
        <p className="muted small">A person's hand: curved paths, slower near the target, a spot on the button rather than its center, a held click. Auto turns it on for a site where a bot detection script or cookie is seen (reCAPTCHA, hCaptcha, Turnstile, Akamai, PerimeterX, DataDome, Kasada, Imperva), for CAPTCHAs and for a saved login; elsewhere the mouse goes straight, which is faster.</p>
      </section>

      <section className="card">
        <h2>Saved browser sessions</h2>
        {toggle("browser_sessions", "use saved browser sessions", "Use saved sessions: a run on a site starts its sandbox browser logged in as you")}
        <p className="muted small">Save a site's login from your own Chrome with <code>nightskill session export https://site --cdp http://127.0.0.1:9222</code>.</p>
        {(data.sessions ?? []).length === 0 ? <p className="muted small">No saved sessions.</p> : (
          <table className="table">
            <thead><tr><th>site</th><th>cookies</th><th>storage origins</th><th>saved</th><th /></tr></thead>
            <tbody>
              {data.sessions.map((x: Json) => (
                <tr key={x.host}>
                  <td><code>{x.host}</code></td><td>{x.cookies}</td><td>{x.origins}</td>
                  <td className="small">{new Date(x.saved_at * 1000).toLocaleString()}</td>
                  <td><button className="btn" onClick={() => api.del(`/api/sessions/${encodeURIComponent(x.host)}`).then(load).catch((e) => setError(e.message))}>Delete</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <p className="muted small">A session file is a key to that account. It stays in your data folder (readable by you only) and is never part of a run's events or database.</p>
      </section>

      <section className="card small">
        <h2>Stack</h2>
        <p>Queue backend: <code>{data.queue_backend}</code> · Embeddings: <code>{data.embedding.provider}</code> <code>{data.embedding.model}</code> ({data.embedding.dim} dims) · Vector store: pgvector</p>
        <p>
          <a href={data.urls.langfuse} target="_blank" rel="noreferrer">Langfuse</a> · <a href={data.urls.grafana} target="_blank" rel="noreferrer">Grafana logs</a> ·{" "}
          <a href={`${data.urls.api}/docs`} target="_blank" rel="noreferrer">API docs</a>
        </p>
      </section>
    </div>
  );
}
