import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, fileUrl, shortTime, type NsEvent, type Run } from "../api";
import ScreenOverlay, { boxFromTarget } from "../components/ScreenOverlay";
import { describeEvent } from "./Live";

type Frame = { observe: NsEvent; after: NsEvent[] };

export function buildFrames(events: NsEvent[], agent: string | null): Frame[] {
  const frames: Frame[] = [];
  const open: Record<string, Frame> = {};
  for (const e of events) {
    if (agent && e.agent_id !== agent) continue;
    const key = e.agent_id ?? "?";
    if (e.type === "observe") {
      const f = { observe: e, after: [] };
      frames.push(f);
      open[key] = f;
    } else if (open[key] && ["decision", "action", "vision", "l1", "group_result"].includes(e.type)) {
      open[key].after.push(e);
    }
  }
  return frames;
}

export default function Timeline() {
  const { runId } = useParams();
  const nav = useNavigate();
  const [events, setEvents] = useState<NsEvent[]>([]);
  const [agent, setAgent] = useState<string | null>(null);
  const [idx, setIdx] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [runs, setRuns] = useState<Run[]>([]);

  useEffect(() => {
    api.get<Run[]>("/api/runs").then((rs) => {
      setRuns(rs);
      if (!runId && rs[0]) nav(`/timeline/${rs[0].id}`, { replace: true });
    }).catch(() => undefined);
  }, [runId, nav]);

  useEffect(() => {
    if (!runId) return;
    api.get<NsEvent[]>(`/api/runs/${runId}/events?limit=20000`).then((ev) => {
      setEvents(ev);
      setIdx(0);
    }).catch(() => undefined);
  }, [runId]);

  const frames = useMemo(() => buildFrames(events, agent), [events, agent]);
  const agents = useMemo(() => Array.from(new Set(events.filter((e) => e.type === "observe").map((e) => e.agent_id))) as string[], [events]);
  const frame = frames[Math.min(idx, frames.length - 1)];

  useEffect(() => {
    if (!playing) return;
    const t = setInterval(() => setIdx((i) => (i + 1 < frames.length ? i + 1 : (setPlaying(false), i))), 1200 / speed);
    return () => clearInterval(t);
  }, [playing, speed, frames.length]);

  const action = frame?.after.find((e) => e.type === "action");
  const decision = frame?.after.find((e) => e.type === "decision");
  const box = action ? boxFromTarget(action.payload.target, action.payload.point) : null;

  return (
    <div className="page">
      <div className="row card">
        <h1>Timeline</h1>
        <select aria-label="Run" value={runId ?? ""} onChange={(e) => nav(`/timeline/${e.target.value}`)}>
          {runs.map((r) => <option key={r.id} value={r.id}>{r.id} ({r.app}, {r.status})</option>)}
        </select>
        <select aria-label="Agent" value={agent ?? ""} onChange={(e) => { setAgent(e.target.value || null); setIdx(0); }}>
          <option value="">all agents</option>
          {agents.map((a) => <option key={a} value={a}>{a}</option>)}
        </select>
        {runId && <Link to={`/live/${runId}`}>live view</Link>}
      </div>

      {!frames.length ? (
        <p className="muted card">No recorded steps for this run yet.</p>
      ) : (
        <>
          <div className="player card">
            <button className="btn" onClick={() => setIdx(0)}>⏮</button>
            <button className="btn" onClick={() => setIdx((i) => Math.max(0, i - 1))}>◀</button>
            <button className="btn primary" onClick={() => setPlaying((p) => !p)}>{playing ? "❚❚ Pause" : "▶ Play"}</button>
            <button className="btn" onClick={() => setIdx((i) => Math.min(frames.length - 1, i + 1))}>▶</button>
            <input className="scrub" type="range" min={0} max={frames.length - 1} value={idx} aria-label="Scrub"
              onChange={(e) => { setIdx(Number(e.target.value)); setPlaying(false); }} />
            <span className="muted small">{idx + 1} / {frames.length}</span>
            <label className="speed">speed
              <select value={speed} onChange={(e) => setSpeed(Number(e.target.value))}>
                {[0.5, 1, 2, 4, 8].map((s) => <option key={s} value={s}>{s}x</option>)}
              </select>
            </label>
          </div>
          <div className="replay">
            <div className="card">
              <div className="screen" style={{ aspectRatio: "1280 / 800" }}>
                {frame.observe.payload.screenshot ? <img src={fileUrl(frame.observe.payload.screenshot)} alt="screen at this step" /> : <div className="noshot">no screenshot</div>}
                <ScreenOverlay boxes={box ? [box] : []} screen={[1280, 800]} />
              </div>
            </div>
            <div className="card">
              <h2>{frame.observe.payload.window}</h2>
              <div className="muted small">
                {shortTime(frame.observe.ts)} · {frame.observe.agent_id} · step {frame.observe.payload.step} · state {frame.observe.payload.state_hash}
                {frame.observe.payload.new_state ? " · new screen" : ""} · perception {frame.observe.payload.perception}
              </div>
              {frame.observe.payload.effect && <p className="small">Effect of the previous action: {frame.observe.payload.effect}</p>}
              {decision && (
                <>
                  <h3>Decision</h3>
                  <p className="small">{decision.payload.summary}</p>
                  {(decision.payload.observations ?? []).length > 0 && <ul className="small">{decision.payload.observations.map((o: string, i: number) => <li key={i}>{o}</li>)}</ul>}
                </>
              )}
              <h3>Events</h3>
              <ul className="feed">
                {frame.after.map((e, i) => <li key={i} className={`ev ev-${e.type}`}><span className="tag">{e.type}</span> {describeEvent(e)}</li>)}
              </ul>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
