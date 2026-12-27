import { useEffect, useRef, useState, useSyncExternalStore } from 'react';
import { Wrench } from 'lucide-react';
import { useStore } from '../store';
import { useText, type T } from '../text';
import { Button, Dialog, Field, Switch, problemText } from '../ui';
import { pieces } from '../words';
import { count } from '../analytics';
import type { Flow, Look } from '../types';

// Which questions were answered with "Not now". They are asked again when the app starts, or with the button in the flow.
let later: string[] = [];
const listeners = new Set<() => void>(), set = (all: string[]) => { later = all; listeners.forEach(tell => tell()); };
export const show = (id: string) => set(later.filter(x => x !== id));

/** What a step was called, with the name of a field where a value goes. */
export const plainLabel = (label: string, flow: Flow, t: T) => pieces(label, flow).map(p => p.text).join('') || t('repair.nameless');

/** Asks about a step that does not find its button, as soon as that happened. `only`: at this flow. */
export function Repairs({ only = '' }: { only?: string }) {
  const { flows, going } = useStore(), hidden = useSyncExternalStore(tell => { listeners.add(tell); return () => listeners.delete(tell); }, () => later);
  const flow = flows?.find(f => f.repair && !hidden.includes(f.repair.id) && (!only || f.name === only) && !(going[f.name] && !going[f.name].ended));
  return flow ? <Ask key={flow.repair!.id} flow={flow} /> : null;
}

function Ask({ flow }: { flow: Flow }) {
  const t = useText(), { bridge, load, tell, again, going } = useStore(), it = flow.repair!;
  const [look, setLook] = useState<Look | null>(null), [pick, setPick] = useState(it.pick), [auto, setAuto] = useState(false), [on, setOn] = useState<boolean | null>(null), [busy, setBusy] = useState(false), here = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    let there = true;
    bridge.ask<Look>('repair.look', { flow: flow.name }).then(l => there && setLook(l), e => there && tell(problemText(e, t)));
    bridge.ask<{ auto_repair: boolean | null }>('settings').then(s => there && setOn(s.auto_repair), () => {});
    return () => { there = false; };
  }, [bridge]); // eslint-disable-line
  // Only the picture moves to the button, not the question around it.
  useEffect(() => { const at = here.current, box = at?.closest('.shot'); if (at && box) box.scrollTo?.(at.offsetLeft - (box.clientWidth - at.offsetWidth) / 2, at.offsetTop - (box.clientHeight - at.offsetHeight) / 2); }, [look]);
  const was = plainLabel(it.label, flow, t), names = look?.names || it.names, now = look?.controls[pick]?.name || names.find(n => n.pick === pick)?.name || (pick === it.pick ? it.guess : '');
  const goesOn = (going[flow.name]?.ended?.status || flow.last?.status) !== 'unsure' && !!(going[flow.name]?.again || look?.given), dismiss = () => set([...later, it.id]);
  const yes = async () => {
    setBusy(true);
    try {
      if (auto) await bridge.ask('settings', { change: { auto_repair: true } });
      await bridge.ask('repair.put', { flow: flow.name, look: it.id, pick });
      count('step_repaired', { how: auto ? 'asked_last_time' : 'asked', step_kind: it.kind, choice: pick === it.pick ? 'guess' : 'other' });
      dismiss();
      if (!again(flow, look?.given || null)) tell(t('repair.done'));
      await load();
    } catch (e) { tell(problemText(e, t)); setBusy(false); void load(); }
  };
  return (
    <Dialog title={t('repair.title')} className="repair" close={() => { count('step_repaired', { how: 'not_now', step_kind: it.kind }); dismiss(); }}>
      <p><b>{flow.title}</b><br />{it.front ? t(now ? 'repair.front' : 'repair.front.ask', { now }) : t(now ? 'repair.guess' : 'repair.ask', { was, now })}</p>
      {look?.picture && <><p className="quiet">{t('repair.point')}</p><div className="shot"><div><img src={look.picture} alt={t('repair.picture')} />
        {look.controls.map((c, n) => <button key={n} ref={n === pick ? here : undefined} type="button" aria-label={c.name || c.css} title={c.name || c.css} aria-pressed={n === pick} onClick={() => setPick(n)}
          style={{ left: `${c.x / look.width * 100}%`, top: `${c.y / look.height * 100}%`, width: `${c.w / look.width * 100}%`, height: `${c.h / look.height * 100}%` }} />)}</div></div></>}
      {names.length > 0 && <Field label={t('repair.which')}><select id="which" value={pick} onChange={e => setPick(Number(e.target.value))}>
        {pick < 0 && <option value={-1}>{t('repair.choose')}</option>}{!names.some(n => n.pick === pick) && pick >= 0 && <option value={pick}>{now}</option>}{names.map(n => <option key={n.pick} value={n.pick}>{n.name}</option>)}</select></Field>}
      {on === false && <Switch id="auto" on={auto} set={setAuto} label={t('repair.auto')} hint={t('repair.auto.sub')} />}
      <div className="buttons"><Button look="main" disabled={busy || pick < 0} onClick={yes}><Wrench size={16} />{t(goesOn ? 'repair.yes' : 'repair.only')}</Button><Button onClick={() => { count('step_repaired', { how: 'not_now', step_kind: it.kind }); dismiss(); }}>{t('repair.no')}</Button></div>
    </Dialog>
  );
}
