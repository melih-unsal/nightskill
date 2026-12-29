import { useEffect, useRef, useState, useSyncExternalStore } from 'react';
import { Check, Sparkles, Wrench } from 'lucide-react';
import { useStore } from '../store';
import { useText, type T } from '../text';
import { Button, Dialog, Field, Switch, problemText } from '../ui';
import { go } from '../route';
import { pieces } from '../words';
import { count } from '../analytics';
import type { Flow, Look } from '../types';

// Which questions were answered with "Not now". The button in the flow asks them again.
const KEPT = 'ns.later', kept = () => { try { return JSON.parse(localStorage.getItem(KEPT) || '[]') as string[]; } catch { return []; } };
let later: string[] = kept();
const listeners = new Set<() => void>(), set = (all: string[]) => { later = all.slice(-50); try { localStorage.setItem(KEPT, JSON.stringify(later)); } catch { /* asked again at the next start */ } listeners.forEach(tell => tell()); };
export const show = (id: string) => set(later.filter(x => x !== id));

/** What a step was called, with the name of a field where a value goes. */
export const plainLabel = (label: string, flow: Flow, t: T) => pieces(label, flow).map(p => p.text).join('') || t('repair.nameless');

/** Asks about a step that does not find its button, as soon as that happened. `only`: at this flow. */
export function Repairs({ only = '' }: { only?: string }) {
  const { flows, going } = useStore(), hidden = useSyncExternalStore(tell => { listeners.add(tell); return () => listeners.delete(tell); }, () => later);
  const flow = flows?.find(f => f.repair && !hidden.includes(f.repair.id) && (!only || f.name === only) && !(going[f.name] && !going[f.name].ended));
  return flow ? <Ask key={flow.repair!.id} flow={flow} stays={!!only} /> : null;
}

function Ask({ flow, stays }: { flow: Flow; stays: boolean }) {
  const t = useText(), { bridge, load, tell, again } = useStore(), it = flow.repair!, answer = it.kind === 'answer';
  const [look, setLook] = useState<Look | null>(null), [pick, setPick] = useState(it.pick), [auto, setAuto] = useState(false), [on, setOn] = useState<boolean | null>(null), [busy, setBusy] = useState(false), [finding, setFinding] = useState(false), here = useRef<HTMLButtonElement>(null);
  const open = useRef(true), chosen = useRef(false);
  /** An answer that is not found by its words is looked for with the person's key. What they clicked in the meantime stays. */
  const find = async (asked: boolean) => {
    setFinding(true);
    const got = await bridge.ask<Partial<Look>>('repair.find', { flow: flow.name }).catch(e => { if (open.current && asked) tell(problemText(e, t)); return null; });
    if (!open.current) return;
    setFinding(false);
    if (got?.controls) { setLook(got as Look); if (!chosen.current && got.pick! >= 0) setPick(got.pick!); }
    if (asked && got && !(got.pick! >= 0)) tell(t(got.controls ? 'answer.none' : 'answer.nokey'));
  };
  useEffect(() => {
    let there = open.current = true;
    bridge.ask<Look>('repair.look', { flow: flow.name }).then(l => {
      if (!there) return;
      setLook(l);
      if (answer && l.pick >= 0) setPick(l.pick);
      // The pages of a flow that was made by saying it went to that provider before.
      if (answer && l.pick < 0 && bridge.surface === 'desktop' && flow.by === 'nightskill') void find(false);
    }, e => there && tell(problemText(e, t)));
    bridge.ask<{ auto_repair: boolean | null }>('settings').then(s => there && setOn(s.auto_repair), () => {});
    return () => { there = open.current = false; };
  }, [bridge]); // eslint-disable-line
  // Only the picture moves to the button, not the question around it.
  useEffect(() => { const at = here.current, box = at?.closest('.shot'); if (at && box) box.scrollTo?.(at.offsetLeft - (box.clientWidth - at.offsetWidth) / 2, at.offsetTop - (box.clientHeight - at.offsetHeight) / 2); }, [look]);
  const was = plainLabel(it.label, flow, t), names = look?.names || it.names, now = look?.controls[pick]?.name || names.find(n => n.pick === pick)?.name || (pick === it.pick ? it.guess : '');
  const choose = (n: number) => { chosen.current = true; setPick(n); };
  const goesOn = again(flow, look?.given || null, false), dismiss = () => set([...later, it.id]);
  const yes = async () => {
    setBusy(true);
    try {
      if (auto) await bridge.ask('settings', { change: { auto_repair: true } });
      await bridge.ask('repair.put', { flow: flow.name, look: it.id, pick });
      count('step_repaired', { how: auto ? 'asked_last_time' : 'asked', step_kind: it.kind, choice: pick === (look?.pick ?? it.pick) ? 'guess' : 'other' });
      dismiss();
      if (!again(flow, look?.given || null) || answer) tell(t(answer ? 'answer.done' : 'repair.done'));
      else if (!stays) go(`flow/${encodeURIComponent(flow.name)}`);  // the rest of the run is to be seen there
      await load();
    } catch (e) { tell(problemText(e, t)); setBusy(false); void load(); }
  };
  return (
    <Dialog title={t(answer ? 'answer.title' : 'repair.title')} className="repair" close={() => { count('step_repaired', { how: 'not_now', step_kind: it.kind }); dismiss(); }}>
      <p><b>{flow.title}</b><br />{answer ? t(now ? 'answer.guess' : 'answer.ask', { was }) : it.front ? t(now ? 'repair.front' : 'repair.front.ask', { now }) : t(now ? 'repair.guess' : 'repair.ask', { was, now })}</p>
      {answer && now && <p className="answer">{now}</p>}
      {answer && !now && bridge.surface === 'desktop' && (finding ? <p className="quiet" role="status">{t('answer.finding')}</p> : look && <Button onClick={() => void find(true)}><Sparkles size={16} />{t('answer.find')}</Button>)}
      {look?.picture && <>{(!answer || now) && <p className="quiet">{t(answer ? 'answer.wrong' : now ? 'repair.point' : 'repair.click')}</p>}<div className={now || answer ? 'shot' : 'shot open'}><div><img src={look.picture} alt={t('repair.picture')} />
        {look.controls.map((c, n) => <button key={n} ref={n === pick ? here : undefined} type="button" aria-label={c.name || c.css} title={c.name || c.css} aria-pressed={n === pick} onClick={() => choose(n)}
          style={{ left: `${c.x / look.width * 100}%`, top: `${c.y / look.height * 100}%`, width: `${c.w / look.width * 100}%`, height: `${c.h / look.height * 100}%` }} />)}</div></div></>}
      {names.length > 0 && !(answer && look?.picture) && <Field label={t(answer ? 'answer.which' : 'repair.which')}><select id="which" value={pick} onChange={e => choose(Number(e.target.value))}>
        {pick < 0 && <option value={-1}>{t('repair.choose')}</option>}{!names.some(n => n.pick === pick) && pick >= 0 && <option value={pick}>{now}</option>}{names.map(n => <option key={n.pick} value={n.pick}>{n.name}</option>)}</select></Field>}
      {on === false && !answer && <Switch id="auto" on={auto} set={setAuto} label={t('repair.auto')} hint={`${t('repair.auto.sub')} ${t('repair.auto.later')}`} />}
      <div className="buttons"><Button look="main" disabled={busy || pick < 0} onClick={yes}>{answer ? <Check size={16} /> : <Wrench size={16} />}{t(answer ? 'answer.yes' : goesOn ? 'repair.yes' : 'repair.only')}</Button><Button onClick={() => { count('step_repaired', { how: 'not_now', step_kind: it.kind }); dismiss(); }}>{t('repair.no')}</Button></div>
    </Dialog>
  );
}
