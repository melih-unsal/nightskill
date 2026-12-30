import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import type { Bridge, Event, Flow, Run } from './types';
import { Problem } from './types';
import { count, siteKind, size } from './analytics';
import { change, settings } from './settings';

export type Going = { run: string; flow: string; how: 'once' | 'table'; card: string; at: number; of: number; began: number; ended?: Run; again?: { command: string; more: Record<string, unknown> }; failed: { row: number; detail: string }[] };
export type Live = { agent: string; op: string; label: string; flow?: string; at: number }[];
type Store = {
  bridge: Bridge; flows: Flow[] | null; load: () => Promise<void>; going: Record<string, Going>; live: Live; clearLive: () => void;
  run: (flow: Flow, given: Record<string, string>, show: boolean) => Promise<Run | null>;
  table: (flow: Flow, how: Record<string, unknown>) => Promise<Run | null>;
  again: (flow: Flow, given: Record<string, unknown> | null, really?: boolean) => boolean;
  clear: (flow: string) => void; stop: (run: string) => void; say: string; tell: (text: string) => void; survey: string; askSurvey: (what: string) => void;
};
const Context = createContext<Store>(null!);
export const useStore = () => useContext(Context);

export function StoreProvider({ bridge, children }: { bridge: Bridge; children: ReactNode }) {
  const [flows, setFlows] = useState<Flow[] | null>(null), [going, setGoing] = useState<Record<string, Going>>({}), [live, setLive] = useState<Live>([]);
  const [say, setSay] = useState(''), [survey, askSurvey] = useState(''), known = useRef<Set<string> | null>(null), flowsNow = useRef<Flow[]>([]);
  const load = useCallback(async () => {
    try {
      const all: Flow[] = await bridge.ask('flows');
      if (known.current) for (const f of all) if (!known.current.has(f.name) && !f.shared) {
        const way = f.by === 'you' ? 'show' : f.by === 'nightskill' ? 'say' : 'agent';
        count('flow_made', { way, agent: way === 'agent' ? f.by : '', steps: size(f.cards.length), site_kind: siteKind(f.site), first: !settings().firstFlow });
        change({ firstFlow: true });
      }
      known.current = new Set(all.map(f => f.name));
      flowsNow.current = all;
      setFlows(all);
    } catch { setFlows(f => f || []); }
  }, [bridge]);
  const tell = useCallback((text: string) => { setSay(text); setTimeout(() => setSay(s => s === text ? '' : s), 3500); }, []);

  useEffect(() => { known.current = null; void load(); }, [load]);
  useEffect(() => bridge.on((e: Event) => {
    if (e.event === 'flows') void load();
    if (e.event === 'live') setLive(l => [...(e.op === 'connected' ? [] : l), { agent: e.agent, op: e.op, label: e.label || '', flow: e.flow, at: Date.now() }].slice(-40));
    if (e.event !== 'run' && e.event !== 'table') return;
    setGoing(all => {
      const now = all[e.flow]?.run === e.run ? all[e.flow] : { run: e.run, flow: e.flow, how: e.event === 'table' ? 'table' as const : 'once' as const, card: '', at: 0, of: 0, began: Date.now(), failed: [] };
      if (e.ended) return { ...all, [e.flow]: { ...now, ended: e as unknown as Run } };
      if (e.event === 'run') return { ...all, [e.flow]: { ...now, card: e.card || now.card } };
      return { ...all, [e.flow]: { ...now, of: e.of ?? now.of, at: e.at ?? now.at, failed: e.row && e.status !== 'done' ? [...now.failed, { row: e.row, detail: e.detail || '' }].slice(-20) : now.failed } };
    });
    if (e.ended) {
      const flow = flowsNow.current.find(f => f.name === e.flow), first = !settings().firstRun && ['done', 'partly'].includes(e.status);
      count('run_ended', { how: e.event === 'table' ? 'table' : 'once', by: ['you', 'schedule', 'web'].includes(e.by) ? e.by : 'agent', result: e.status, problem: e.problem || '', step_kind: flow?.cards.find(c => c.id === e.card)?.kind || '',
        rows: e.rows ? size(Object.values(e.rows as Record<string, number>).reduce((a, b) => a + b, 0)) : '', seconds: size(Math.round(e.seconds || 0)), first, site_kind: siteKind(flow?.site || '') });
      if (e.repaired?.length) count('step_repaired', { how: 'by_itself' });
      if (first) { change({ firstRun: true }); if (bridge.surface === 'desktop' && !settings().asked.includes('first')) setTimeout(() => askSurvey('first'), 1500); }
      void load();
    }
  }), [bridge, load]);

  const start = useCallback(async (command: string, flow: Flow, more: Record<string, unknown>): Promise<Run | null> => {
    const run = Math.random().toString(36).slice(2, 12);
    setGoing(all => ({ ...all, [flow.name]: { run, flow: flow.name, how: command === 'run' ? 'once' : 'table', card: '', at: 0, of: 0, began: Date.now(), failed: [], again: { command, more } } }));
    try { return await bridge.ask<Run>(command, { flow: flow.name, run, ...more }); } catch (e) {
      const p = e instanceof Problem ? e : new Problem(String(e));
      const ended: Run = { id: run, flow: flow.name, title: flow.title, at: new Date().toISOString(), by: 'you', status: 'failed', problem: p.problem, detail: p.message };
      setGoing(all => ({ ...all, [flow.name]: { ...all[flow.name], ended } }));
      return ended;
    }
  }, [bridge]);
  const goingNow = useRef(going);
  goingNow.current = going;
  const store = useMemo<Store>(() => ({
    bridge, flows, load, going, live, say, tell, survey, askSurvey, clearLive: () => setLive([]),
    run: (flow, given, show) => start('run', flow, { given, show }), table: (flow, how) => start('table.run', flow, how),
    // What stopped goes on: the same rows or the same values as before. Not when something may have been saved already, and never a run that was done.
    again: (flow, given, really = true) => {
      const last = goingNow.current[flow.name], how = ['failed', 'partly'].includes(last?.ended?.status || '') ? last.again : undefined;
      if ((last?.ended?.status || flow.last?.status) === 'unsure') return false;
      if (!really) return !!(how || given);
      if (how) void start(how.command, flow, { ...how.more, again: false, only: undefined, there: undefined }); else if (given) void start('run', flow, { given }); else return false;
      return true;
    },
    clear: flow => setGoing(all => { const { [flow]: _, ...rest } = all; return rest; }), stop: run => { void bridge.ask('run.stop', { run }).catch(() => {}); },
  }), [bridge, flows, load, going, live, say, tell, survey, start]);
  return <Context.Provider value={store}>{children}</Context.Provider>;
}
