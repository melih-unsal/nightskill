import { useRef, useState } from "react";
import { api } from "../api";

export type Candidate = {
  key: string;
  source: "config" | "installed" | "apt" | "web" | "deb";
  title: string;
  description?: string;
  reason?: string;
  install?: boolean;
  confidence?: number;
  app_name?: string | null;
  package?: string | null;
  url?: string | null;
};
export type FindResult = { status: "found" | "confirm" | "not_found"; query: string; message: string; candidates: Candidate[] };
export type ReadyApp = { name: string; title: string };

const SOURCE: Record<Candidate["source"], string> = {
  config: "ready in the sandbox",
  installed: "installed in the sandbox",
  apt: "apt package",
  web: "web app",
  deb: ".deb package",
};

function yesLabel(c: Candidate) {
  if (c.source === "apt") return `Yes, install ${c.package} with apt`;
  if (c.source === "deb") return "Yes, download and install it";
  return "Yes, use it";
}

/**
 * Type an app's name, describe it, or paste a link. The app finder (POST /api/apps/find) says whether the
 * sandbox has it, asks "did you mean ...?" when it is not sure, and offers to install it with apt. Nothing is
 * installed until the user presses yes (POST /api/apps/accept).
 */
export default function AppFinder({ onReady }: { onReady: (app: ReadyApp | null) => void }) {
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [result, setResult] = useState<FindResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const input = useRef<HTMLInputElement>(null);

  const find = async () => {
    if (!query.trim()) return;
    setError(null);
    setResult(null);
    onReady(null);
    setBusy("Looking for it in the sandbox and in apt...");
    try {
      const res = await api.post<FindResult>("/api/apps/find", { query });
      setResult(res);
      // An exact app the sandbox can start right away needs no question.
      if (res.status === "found" && res.candidates[0]?.source === "config") {
        onReady({ name: res.candidates[0].app_name!, title: res.candidates[0].title });
      }
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(null);
    }
  };

  const accept = async (c: Candidate) => {
    setError(null);
    setBusy(c.install
      ? `Installing ${c.package ?? c.title} in the sandbox. This can take a minute or two...`
      : `Preparing ${c.title}: starting it once to learn its window...`);
    try {
      const app = await api.post<{ name: string; title?: string }>("/api/apps/accept", { candidate: c });
      setResult({ status: "found", query, message: `${app.title ?? c.title} is ready.`, candidates: [{ ...c, source: "config", app_name: app.name, install: false }] });
      onReady({ name: app.name, title: app.title ?? c.title });
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(null);
    }
  };

  const reject = () => {
    setResult({ status: "not_found", query, message: "Describe it differently, type its exact name, or paste a link.", candidates: [] });
    onReady(null);
    input.current?.focus();
  };

  const found = result?.status === "found" ? result.candidates[0] : null;
  return (
    <div className="finder">
      <form className="start" onSubmit={(e) => { e.preventDefault(); find(); }}>
        <input
          ref={input}
          aria-label="App to learn"
          placeholder='An app ("LibreOffice Calc"), a kind of app ("a paint program") or a link'
          value={query}
          onChange={(e) => { setQuery(e.target.value); if (result) { setResult(null); onReady(null); } }}
        />
        <button className="btn" type="submit" disabled={!query.trim() || !!busy}>Find app</button>
      </form>
      {busy && <p className="muted small" role="status">{busy}</p>}
      {error && <p className="error small" role="alert">{error}</p>}

      {found && found.source !== "config" && !busy && (
        // Installed but not configured yet, or a web link: one click registers it.
        <div className="candidates">
          <div className="candidate">
            <div><strong>{found.title}</strong> <span className="badge">{SOURCE[found.source]}</span></div>
            <div className="muted small">{result!.message}</div>
            <button className="btn primary" onClick={() => accept(found)}>Use {found.title}</button>
          </div>
        </div>
      )}
      {found && found.source === "config" && <p className="small ok" role="status">✓ {result!.message}</p>}

      {result?.status === "confirm" && !busy && (
        <div className="candidates">
          <p><strong>{result.message}</strong></p>
          {result.candidates.map((c) => (
            <div key={c.key} className="candidate">
              <div><strong>{c.title}</strong> <span className="badge">{SOURCE[c.source]}</span></div>
              {c.description && <div className="muted small">{c.description}</div>}
              {c.reason && <div className="small">{c.reason}</div>}
              <button className="btn primary" onClick={() => accept(c)}>{yesLabel(c)}</button>
            </div>
          ))}
          <button className="btn" onClick={reject}>No, I meant something else</button>
        </div>
      )}
      {result?.status === "not_found" && <p className="muted small">{result.message}</p>}
    </div>
  );
}
