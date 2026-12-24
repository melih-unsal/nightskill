import { useEffect, useState } from "react";
import { api, type Json } from "../api";

type Agent = { agent: string; label: string; dir: string; note?: string; commands?: Record<string, string> };

function Command({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="command">
      <pre><code>{text}</code></pre>
      <button className="btn" onClick={() => { navigator.clipboard?.writeText(text); setCopied(true); setTimeout(() => setCopied(false), 1500); }}>
        {copied ? "copied" : "copy"}
      </button>
    </div>
  );
}

/**
 * Copies an app's skills into Claude Code, Codex, Gemini CLI, GitHub Copilot CLI or OpenClaw, only when asked.
 * The API usually runs in a container without your home folder: then it shows the commands to run instead.
 */
export default function InstallSkills({ app, disabled }: { app: string; disabled: boolean }) {
  const [agents, setAgents] = useState<Agent[]>([]);
  const [agent, setAgent] = useState(() => localStorage.getItem("nightskill.skillAgent") || "claude");
  const [result, setResult] = useState<Json | null>(null);

  useEffect(() => {
    setResult(null);
    api.get<Agent[]>(`/api/skill-agents?app=${encodeURIComponent(app)}`).then(setAgents).catch(() => setAgents([]));
  }, [app]);

  const chosen = agents.find((a) => a.agent === agent) ?? agents[0];
  const run = async () => {
    if (!chosen || !confirm(`Copy the skills of ${app} into ${chosen.label} (${chosen.dir})?`)) return;
    setResult(await api.post(`/api/apps/${app}/install-skills`, { agent: chosen.agent }));
  };

  return (
    <>
      <span className="install">
        <select aria-label="Coding agent" value={chosen?.agent ?? agent}
          onChange={(e) => { setAgent(e.target.value); localStorage.setItem("nightskill.skillAgent", e.target.value); setResult(null); }}>
          {agents.map((a) => <option key={a.agent} value={a.agent}>{a.label}</option>)}
        </select>
        <button className="btn primary" disabled={disabled || !chosen} onClick={run}
          title={chosen ? `Copy the verified skills to ${chosen.dir}. Only happens when you press this.` : undefined}>
          Install skills{chosen ? ` into ${chosen.label}` : ""}
        </button>
      </span>
      {result && chosen && (
        <div className="card small install-result" role="status">
          {result.error ? (
            <>
              <p>The nightskill API cannot reach your home folder ({result.error}). Run this on your machine, in the nightskill folder:</p>
              <Command text={result.commands.nightskill} />
              <p className="muted">or without the nightskill CLI:</p>
              <Command text={result.commands.copy} />
            </>
          ) : (
            <p>
              Installed {result.installed.length} skill(s) into {result.target}.
              {result.skipped?.length ? ` Skipped: ${result.skipped.join(", ")}.` : ""}
            </p>
          )}
          {chosen.note && <p className="muted">{chosen.note}</p>}
          <p>Then let {chosen.label} use the tools: register the MCP server (keep the sandbox running).</p>
          <Command text={result.commands.requirements} />
          <Command text={result.commands.mcp} />
        </div>
      )}
    </>
  );
}
