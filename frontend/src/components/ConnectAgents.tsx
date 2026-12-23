import { useEffect, useState } from "react";
import { api, type Json } from "../api";

type Agent = { agent: string; label: string; here: boolean };

/** One button per coding agent: copies the app's skills into its folder and registers the app's MCP server there. */
export default function ConnectAgents({ app, title }: { app: string; title: string }) {
  const [agents, setAgents] = useState<Agent[]>([]);
  const [busy, setBusy] = useState("");
  const [result, setResult] = useState<Json | null>(null);

  useEffect(() => { api.get<Agent[]>("/api/agents").then(setAgents).catch(() => setAgents([])); }, []);
  useEffect(() => setResult(null), [app]);

  const connect = async (a: Agent) => {
    setBusy(a.agent);
    setResult(null);
    try {
      setResult(await api.post(`/api/tools-of/${encodeURIComponent(app)}/connect`, { agent: a.agent }));
    } catch (e) {
      setResult({ label: a.label, connected: false, error: (e as Error).message });
    }
    setBusy("");
  };

  return (
    <div className="connect">
      <span className="muted small">Use {title} from</span>
      {agents.map((a) => (
        <button key={a.agent} className="btn" disabled={!!busy || !a.here} onClick={() => connect(a)}
          title={a.here ? `Copies the skills and registers the MCP server of ${title} in ${a.label}` : `${a.label} was not found on this computer`}>
          {busy === a.agent ? "Installing..." : `Install to ${a.label}`}
        </button>
      ))}
      {result && (
        <div className="card inner small" role="status">
          {result.connected
            ? <p>{title} is installed in {result.label}. Start a new session there and ask for it in your own words.</p>
            : <>
                <p>{result.label}: {result.error}</p>
                {result.command && <><p className="muted">You can do it by hand:</p><pre><code>{result.command}</code></pre></>}
              </>}
        </div>
      )}
    </div>
  );
}
