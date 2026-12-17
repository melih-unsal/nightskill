export type Json = Record<string, any>;

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T = any>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) {
    let msg = res.statusText;
    try {
      const j = await res.json();
      msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail ?? j);
    } catch {
      /* not json */
    }
    throw new ApiError(res.status, msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  get: <T = any>(p: string) => request<T>("GET", p),
  post: <T = any>(p: string, b?: unknown) => request<T>("POST", p, b ?? {}),
  put: <T = any>(p: string, b?: unknown) => request<T>("PUT", p, b ?? {}),
  del: <T = any>(p: string) => request<T>("DELETE", p),
};

export type Run = {
  id: string;
  app: string;
  goal: string;
  status: string;
  pause_reason?: string | null;
  budget_usd: number;
  cost_usd: number;
  created_at: string;
  summary?: Json;
  error?: string | null;
};

export type Group = {
  id: string;
  key: string;
  title: string;
  objective: string;
  tools: string[];
  budget: Json;
  depends_on: string[];
  status: string;
  agent_id?: string;
  slot?: string;
  steps: number;
  cost_usd: number;
  result: Json;
};

export type Slot = {
  name: string; index: number; api_url: string; vnc_url: string; platform?: string; holder?: Json | null; healthy?: boolean;
};

export type RunDetail = {
  run: Run;
  groups: Group[];
  control: { mode: string; step_seq: number; speed: number; reason?: string | null };
  slots: Slot[];
  alive: boolean;
  screen?: [number, number];
};

export type NsEvent = {
  id?: number;
  run_id: string | null;
  type: string;
  agent_id?: string | null;
  group_id?: string | null;
  payload: Json;
  ts: string;
};

export const fileUrl = (path?: string | null) => (path ? `/api/files/${path}` : "");
export const usd = (v: number | null | undefined, digits = 4) => `$${Number(v ?? 0).toFixed(digits)}`;
export const shortTime = (ts: string) => new Date(ts).toLocaleTimeString();
