import { api } from "../api";

type Props = { runId: string; mode: string; speed: number; status: string; onChange?: () => void };

const SPEEDS = [0.25, 0.5, 1, 2, 4];

export default function PlayerControls({ runId, mode, speed, status, onChange }: Props) {
  const finished = ["done", "failed", "stopped"].includes(status);
  const send = async (action: string, extra: Record<string, unknown> = {}) => {
    await api.post(`/api/runs/${runId}/control`, { action, ...extra });
    onChange?.();
  };
  return (
    <div className="player" role="toolbar" aria-label="Run controls">
      {mode === "paused" ? (
        <button className="btn primary" disabled={finished} onClick={() => send("resume")} title="Resume">
          ▶ Resume
        </button>
      ) : (
        <button className="btn" disabled={finished} onClick={() => send("pause")} title="Pause at the next safe point">
          ❚❚ Pause
        </button>
      )}
      <button className="btn" disabled={finished || mode !== "paused"} onClick={() => send("step")} title="Run exactly one action">
        ⏭ Step
      </button>
      <button className="btn danger" disabled={finished} onClick={() => confirm("Stop this run for good?") && send("stop")}>
        ■ Stop
      </button>
      <label className="speed">
        speed
        <select value={speed} onChange={(e) => send("speed", { speed: Number(e.target.value) })} disabled={finished}>
          {SPEEDS.map((s) => (
            <option key={s} value={s}>
              {s}x
            </option>
          ))}
        </select>
      </label>
    </div>
  );
}
