import { useEffect, useMemo, useRef, useState } from 'react';
import { ArrowLeft, Check, Copy, Eye, FileSpreadsheet, Pencil, Play, Square, Trash2, TriangleAlert, Wrench, X } from 'lucide-react';
import { useStore, type Going } from '../store';
import { useText, type T } from '../text';
import { go } from '../route';
import { Canvas, type Lit, type Trigger } from '../Canvas';
import { Answer, Button, Dialog, Field, Switch, Tabs, problemText } from '../ui';
import { about, cardTitle, duration, fileName, plain, secretItem, when } from '../words';
import { count } from '../analytics';
import { Match } from './Match';
import { show as showRepair, plainLabel } from './Repair';
import { Problem, type Card, type Flow as FlowType, type Item, type Login, type Reopened, type ReopenedRows, type Run, type Schedule, type Table } from '../types';

type Change = Record<string, unknown>;
type Panel = 'once' | 'table' | 'schedule' | 'share' | 'history';
const text = (value: string | string[]) => Array.isArray(value) ? value.join('\n') : value || '';

export function Flow({ name }: { name: string }) {
  const t = useText(), { bridge, flows, load, going, tell, live } = useStore();
  const [flow, setFlow] = useState<FlowType | null | undefined>(undefined), [panel, setPanel] = useState<Panel>('once'), [chosen, choose] = useState('');
  const [schedules, setSchedules] = useState<Schedule[]>([]), [table, setTable] = useState<Table | null>(null), [naming, setNaming] = useState(false), [removing, setRemoving] = useState(false), [lists, setLists] = useState<Schedule | null>(null);
  const listed = flows?.find(f => f.name === name);
  useEffect(() => { choose(''); setTable(null); setPanel('once'); setLists(null); }, [name]);
  const plan = () => bridge.ask<Schedule[]>('schedule').then(all => setSchedules(all.filter(s => s.flow === name)), () => {});
  useEffect(() => {
    let here = true;
    bridge.ask<FlowType>('flow', { flow: name }).then(f => here && setFlow(f), () => here && setFlow(null));
    bridge.ask<Schedule[]>('schedule').then(all => here && setSchedules(all.filter(s => s.flow === name)), () => {});
    return () => { here = false; };
  }, [bridge, name, listed?.changed, listed?.title, listed?.repair?.id, t.lang, listed?.last?.at]);

  const now: Going | undefined = going[name], mine = bridge.surface !== 'web';
  const lit: Lit = !now ? { card: '', state: '' } : now.ended
    ? now.ended.status === 'done' || now.ended.status === 'partly' ? { card: '', state: 'done' } : { card: now.ended.card || now.card, state: ['failed', 'unsure'].includes(now.ended.status) && (now.ended.card || now.card) ? 'failed' : '' }
    : { card: now.card, state: 'running' };
  const next = schedules.find(s => s.on), waits = schedules.find(s => !!s.waiting);
  const trigger: Trigger = panel === 'table' && table ? { kind: 'table', text: t('flow.start.table', { name: table.name }) }
    : next && panel === 'schedule' ? { kind: 'time', text: t('flow.start.time', { days: days(next.days, t), time: next.at }) } : { kind: 'run', text: t('flow.start.run') };

  if (flow === undefined) return <main><p className="quiet">{t('loading')}</p></main>;
  if (flow === null) return <main><p>{t('flow.gone')}</p><Button onClick={() => go('')}>{t('nav.home')}</Button></main>;

  const change = async (changes: Change[]) => {
    try { setFlow(await bridge.ask<FlowType>('change', { flow: name, changes })); void load(); return true; } catch (e) { tell(problemText(e, t)); return false; }
  };
  const card = flow.cards.find(c => c.id === chosen);
  const by = flow.shared ? t('flow.by.link') : flow.by === 'you' || !flow.by ? t('flow.by.you') : t('flow.by', { who: flow.by });
  const panels: [Panel, string][] = [['once', t('flow.once')], ...(mine ? [['table', t('flow.table')], ['schedule', t('flow.schedule')], ['share', t('flow.share')]] as [Panel, string][] : []), ['history', t('flow.history')]];
  return (
    <main className="page-flow">
      <header className="title">
        <button type="button" className="icon" aria-label={t('nav.home')} onClick={() => go('')}><ArrowLeft size={20} /></button>
        <div>{naming ? <form onSubmit={async e => { e.preventDefault(); const title = new FormData(e.currentTarget).get('title'); if (await change([{ do: 'title', title }])) setNaming(false); }}>
          <input name="title" aria-label={t('flow.rename')} defaultValue={flow.title} autoFocus maxLength={120} /><Button type="submit" look="main">{t('edit.save')}</Button></form>
          : <h1>{flow.title}<button type="button" className="icon" aria-label={t('flow.rename')} title={t('flow.rename')} onClick={() => setNaming(true)}><Pencil size={16} /></button></h1>}
          <p><span>{by}</span><span className={flow.acts ? 'acts' : ''}>{t(flow.acts ? 'flow.acts' : 'flow.reads')}</span></p></div>
        <span className="tools">{mine && <button type="button" className="icon" title={t('flow.copy')} aria-label={t('flow.copy')} onClick={async () => { const made = await bridge.ask<FlowType>('copy', { flow: name, title: `${flow.title} 2` }); await load(); go(`flow/${made.name}`); }}><Copy size={18} /></button>}
          <button type="button" className="icon" title={t('flow.remove')} aria-label={t('flow.remove')} onClick={() => setRemoving(true)}><Trash2 size={18} /></button></span>
      </header>
      {waits && !lists && <div className="note waits" role="status"><p><b>{t('wait.title', { n: waits.waiting! })}</b><span>{waits.strange && `${t('wait.strange', { n: waits.strange[0], m: waits.strange[1] })} `}{(!waits.strange || !waits.lists?.first) && t(waits.lists?.first ? 'wait.sub' : 'wait.there')}{waits.since && ` ${t('wait.since', { when: when(waits.since, t.lang) })}`}</span></p>
        {waits.lists?.first && <><Button look="main" onClick={() => { choose(''); setTable(null); setLists(waits); setPanel('table'); }}>{t('wait.look')}</Button>
          <Button look="quiet" onClick={async () => { try { await bridge.ask('match.leave', { flow: name }); } catch (e) { tell(problemText(e, t)); } void plan(); }}>{t('wait.leave')}</Button></>}</div>}
      <div className="work">
        <Canvas flow={flow} trigger={trigger} lit={lit} chosen={chosen} choose={mine ? choose : undefined} />
        <aside>
          {card ? <Edit key={card.id + flow.changed} card={card} flow={flow} change={change} close={() => choose('')} /> : <>
            <Tabs all={panels} now={panel} set={setPanel} label={flow.title} />
            {panel === 'once' && <Once flow={flow} now={now?.how === 'once' ? now : undefined} busy={!!now && !now.ended} />}
            {panel === 'table' && <Rows flow={flow} now={now?.how === 'table' ? now : undefined} busy={!!now && !now.ended} table={table} setTable={setTable} lists={lists} looked={() => { setLists(null); void plan(); }} />}
            {panel === 'schedule' && <Times flow={flow} all={schedules} set={setSchedules} table={table} />}
            {panel === 'share' && <Share flow={flow} />}
            {panel === 'history' && <Past flow={flow} key={live.length + (now?.ended?.at || '')} />}
          </>}
        </aside>
      </div>
      {removing && <Dialog title={t('flow.remove')} close={() => setRemoving(false)}><p>{t('flow.remove.sure', { title: flow.title })}</p>
        <div className="buttons"><Button look="danger" onClick={async () => { await bridge.ask('remove', { flow: name }); await load(); go(''); }}>{t('flow.remove')}</Button><Button onClick={() => setRemoving(false)}>{t('ok.no')}</Button></div></Dialog>}
    </main>
  );
}

export function days(these: number[], t: T) {
  if (these.length === 7 || !these.length) return t('schedule.every');
  if (these.length === 5 && these.every(d => d < 5)) return t('schedule.week');
  return these.map(d => t.days[d]).join(', ');
}

/** The end of a run in a sentence, and what to do next. */
export function Ended({ run, flow, clear }: { run: Run; flow: FlowType; clear?: () => void }) {
  const t = useText(), { bridge, tell, load, going, run: start } = useStore(), rows = run.rows, last = going[flow.name]?.again;
  const kind = run.problem || 'other', [waiting, setWaiting] = useState(false);
  const again = run.reopened, wrong = again && typeof again.wrong === 'number' ? again.wrong : 0, good = run.status === 'done' || run.status === 'partly', differs = kind === 'differs' && run.status === 'unsure';
  const all = rows ? Object.values(rows).reduce((a, b) => a + b, 0) : 0, unsure = Math.max(0, (rows?.unsure || 0) - wrong);
  const asked = clear && unsure > 0 && last?.command === 'table.run', box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (clear) box.current?.scrollIntoView?.({ block: 'nearest', behavior: 'smooth' }); }, [run.id]);  // the button that started it can be far below
  return (
    <div ref={box} className={`ended ${wrong ? 'unsure' : kind === 'nologin' ? 'partly' : run.status}`} role="status">
      <header>{run.status === 'done' && !wrong ? <Check size={20} /> : <TriangleAlert size={20} />}<b>{t(wrong && good ? 'reopen.rows.title' : differs ? 'reopen.title' : kind === 'nologin' && clear ? 'login.first' : `run.${run.status}`, { n: wrong, all })}</b>{!!run.seconds && <small>{t('run.took', { time: duration(run.seconds, t) })}</small>}
        {clear && <button type="button" className="icon" aria-label={t('ok.close')} onClick={clear}><X size={16} /></button>}</header>
      {run.answer && good && <div className="said"><p className={run.answer.includes('\n') ? 'answer list' : 'answer'}>{run.answer}</p><button type="button" className="icon" title={t('answer.copy')} aria-label={t('answer.copy')} onClick={() => void navigator.clipboard.writeText(run.answer!).then(() => tell(t('answer.copied')), () => {})}><Copy size={16} /></button></div>}
      {run.answer && good && clear && flow.placed && <button type="button" className="link" onClick={async () => { try { await bridge.ask('repair.undo', { flow: flow.name }); count('step_repaired', { how: 'taken_back' }); clear(); await load(); } catch (e) { tell(problemText(e, t)); } }}>{t('answer.undo')}</button>}
      {run.repaired?.map((m, n) => <p key={n}>{t(m.front ? 'repair.did.front' : 'repair.did', { was: plainLabel(m.was, flow, t), now: m.now })}</p>)}
      {!!run.repaired?.length && clear && <button type="button" className="link" onClick={async () => { try { await bridge.ask('repair.undo', { flow: flow.name }); count('step_repaired', { how: 'taken_back' }); clear(); await load(); } catch (e) { tell(problemText(e, t)); } }}>{t('repair.undo')}</button>}
      {run.strange && <p>{t('wait.strange', { n: run.strange[0], m: run.strange[1] })}</p>}
      {rows && !all && !run.strange && <p>{t('run.nothing')}</p>}
      {rows && all > 0 && (!wrong || (rows.done || 0) + wrong !== all) && <p>{t('run.rows', { done: rows.done || 0, all })}</p>}
      {!!run.waiting && <p>{t('wait.title', { n: run.waiting })}</p>}
      {again && <Compared of={again} flow={flow} clear={clear} />}
      {unsure > 0 && <p>{t('table.unsure', { n: unsure })}</p>}
      {asked && <Unsure run={run} flow={flow} how={last.more} />}
      {!!run.missed?.length && <ul>{run.missed.filter(m => !(asked && m.unsure && m.problem !== 'differs')).slice(0, 5).map(m => <li key={m.row}><b>{m.name || t('reopen.row', { row: m.row })}</b><span>{m.name && `${t('reopen.row', { row: m.row })}. `}{m.empty ? t('table.missed.empty', { field: m.empty }) : m.what ? t(`problem.${m.problem}`, { what: m.what }) : ['missing', 'answer', 'offline', 'busy', 'broken', 'blocked'].includes(m.problem || '') ? problemText(m.problem, t) : m.detail}</span></li>)}</ul>}
      {!!run.missed && all - (rows?.done || 0) > Math.min(5, run.missed.length) && <p>{t('reopen.rows.more', { n: all - (rows?.done || 0) - Math.min(5, run.missed.length) })}</p>}
      {run.result && bridge.surface === 'desktop' && <Button onClick={() => window.nightskill!.open(run.result!)}><FileSpreadsheet size={16} />{t('table.result')}</Button>}
      {run.result && bridge.surface === 'demo' && <p className="file"><FileSpreadsheet size={16} />{run.result}</p>}
      {clear && run.status === 'stopped' && flow.acts && !rows && <p>{t(run.sent || flow.cards.slice(0, flow.cards.findIndex(c => c.id === run.card) + 1).some(c => c.sends) ? 'run.halfway' : 'run.before')}</p>}
      {!good && run.status !== 'stopped' && <>
        {!(differs && again) && <p>{run.what ? t(`problem.${kind}`, { what: run.what }) : clear && flow.repair ? t(flow.repair.kind === 'answer' ? 'answer.why' : 'repair.why') : problemText(kind, t)}</p>}{run.status === 'unsure' && !differs && <p>{t('run.look')}</p>}
        {clear && ['nologin', 'wronglogin'].includes(kind) && bridge.surface !== 'web' && <LoginForm site={flow.site} clear={clear} />}
        {['login', 'password', 'blocked'].includes(kind) && bridge.surface === 'desktop' && <Button look="main" disabled={waiting} onClick={async () => {
          setWaiting(true);
          try { await bridge.ask('site.signin', { site: flow.site }); await load(); clear?.(); } catch (e) { tell(problemText(e, t)); } finally { setWaiting(false); }
        }}>{waiting ? t('show.now') : t('problem.signin')}</Button>}
        {clear && flow.repair && !run.what && <Button look="main" onClick={() => showRepair(flow.repair!.id)}><Wrench size={16} />{t(flow.repair.kind === 'answer' ? 'answer.button' : 'repair.button')}</Button>}
        {clear && ['missing', 'answer', 'broken'].includes(kind) && !flow.repair && bridge.surface === 'desktop' && last?.command === 'run' && !last.more.show && <Button look="main" onClick={() => void start(flow, last.more.given as Record<string, string>, true)}><Eye size={16} />{t('run.watch')}</Button>}
        {['missing', 'answer'].includes(kind) && !flow.repair && bridge.surface === 'desktop' && <Button onClick={() => go(kind === 'answer' ? 'teach' : 'teach/show')}>{t(kind === 'answer' ? 'nav.teach' : 'teach.show')}</Button>}
        {run.detail && <details><summary>{t('run.more')}</summary><pre>{run.detail}</pre></details>}</>}
    </div>
  );
}

/** The name and the password for a site that signs in with them. They go to the logins of this computer. */
function LoginForm({ site, clear }: { site: string; clear: () => void }) {
  const t = useText(), { bridge, tell } = useStore(), [user, setUser] = useState(''), [password, setPassword] = useState('');
  useEffect(() => { bridge.ask<Login[]>('logins').then(all => setUser(was => was || all.find(l => l.site === site && l.how === 'password')?.user || ''), () => {}); }, [bridge, site]);
  const ready = !!user.trim() && !!password, save = async () => { try { await bridge.ask('login.save', { site, user: user.trim(), password }); tell(t('login.saved')); clear(); } catch (x) { tell(problemText(x, t)); } };
  // No <form>: it stands inside the one of the run.
  return <div className="login" role="group" onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); if (ready) void save(); } }}>
    <Field label={t('login.user')}><input id="login-user" value={user} autoComplete="off" spellCheck={false} onChange={e => setUser(e.target.value)} /></Field>
    <Field label={t('login.password')} hint={t('login.kept')}><input id="login-password" type="password" value={password} autoComplete="off" onChange={e => setPassword(e.target.value)} /></Field>
    <Button look="main" disabled={!ready} onClick={save}>{t('login.save')}</Button></div>;
}

/** Rows that may be on the site already. Only a person can look: they tick those that are not there, and no other row runs. */
function Unsure({ run, flow, how }: { run: Run; flow: FlowType; how: Record<string, unknown> }) {
  const t = useText(), { table } = useStore(), rows = (run.missed || []).filter(m => m.unsure && m.problem !== 'differs'), [gone, setGone] = useState<number[]>([]);
  if (!rows.length) return null;
  return (
    <fieldset className="unsure"><legend>{t('unsure.which')}</legend>
      {rows.map(m => <label key={m.row}><input type="checkbox" checked={gone.includes(m.row)} onChange={e => setGone(e.target.checked ? [...gone, m.row] : gone.filter(r => r !== m.row))} /><span>{m.name && <b>{m.name}</b>} {t('reopen.row', { row: m.row })}</span></label>)}
      <Button onClick={() => void table(flow, { ...how, again: false, limit: 0, only: gone, there: rows.map(m => m.row).filter(r => !gone.includes(r)) })}>{gone.length ? t(gone.length < rows.length ? 'unsure.some' : 'unsure.run', { n: gone.length }) : t('unsure.there')}</Button>
    </fieldset>);
}

/** What a record looked like when it was opened again after saving. */
function Compared({ of, flow, clear }: { of: Reopened | ReopenedRows; flow: FlowType; clear?: () => void }) {
  const t = useText(), { bridge, tell, load } = useStore();
  const rows = typeof of.same === 'number' ? of as ReopenedRows : null, one = rows ? null : of as Reopened;
  const fields = rows ? Object.keys(rows.fields) : one!.wrong.map(w => w.key), wrong = rows ? rows.wrong > 0 : one!.wrong.length > 0;
  const shown = rows?.rows?.slice(0, 5) || [], has = (w: Reopened['wrong'][number]) => t(!w.label ? 'reopen.nowhere' : w.is === '' ? 'reopen.empty' : w.is === null ? 'reopen.gone' : bridge.surface === 'web' ? 'reopen.another' : 'reopen.other', { field: w.label, is: w.is || '' });
  const fine = async () => { try { await bridge.ask('change', { flow: flow.name, changes: [{ do: 'fine', fields }] }); clear?.(); await load(); } catch (e) { tell(problemText(e, t)); } };
  return <>
    {rows && <>{rows.same > 0 && <p>{t('reopen.rows', { n: rows.same })}</p>}{rows.unseen > 0 && <p>{t('reopen.rows.lost', { n: rows.unseen })}</p>}
      {shown.length > 0 && <ul>{shown.map(r => <li key={r.row}><b>{r.name || t('reopen.row', { row: r.row })}</b><span>{r.name && `${t('reopen.row', { row: r.row })}. `}{r.wrong.map(has).join(' ')}</span></li>)}</ul>}
      {rows.wrong > shown.length && shown.length > 0 && <p>{t('reopen.rows.more', { n: rows.wrong - shown.length })}</p>}</>}
    {one && <>{one.wrong.map(w => <p key={w.key}>{has(w)} {w.typed && t('reopen.typed', { typed: w.typed })}</p>)}
      {one.same.length > 0 && <p>{t('reopen.same', { fields: one.same.join(', ') })}</p>}
      {!wrong && one.unseen.length > 0 && <p className="quiet">{one.same.length ? t('reopen.unseen', { fields: one.unseen.join(', ') }) : t('reopen.lost')}</p>}</>}
    {wrong && clear && bridge.surface !== 'web' && <button type="button" className="link" onClick={fine}>{t('reopen.fine')}</button>}
  </>;
}

/** Whether a saved record is opened again. Only for a flow that saves something. */
function Again({ flow }: { flow: FlowType }) {
  const t = useText(), { bridge, tell, load } = useStore(), [on, set] = useState(flow.reopens !== false);
  if (!flow.acts || !flow.inputs.length || flow.reopens === undefined || bridge.surface === 'web') return null;
  return <Switch id="reopen" on={on} label={t('reopen.on')} hint={t('reopen.on.sub')} set={async is => {
    set(is);
    try { await bridge.ask('change', { flow: flow.name, changes: [{ do: 'reopen', on: is }] }); await load(); } catch (e) { set(!is); tell(problemText(e, t)); }
  }} />;
}

/** The value of the last time as a person says it. */
const said = (i: FlowType['inputs'][number], t: T) => i.options?.join() === 'yes,no' && i.example ? t(i.example === 'yes' ? 'card.yes' : 'card.no') : text(i.example);

function Once({ flow, now, busy }: { flow: FlowType; now?: Going; busy: boolean }) {
  const t = useText(), { run, stop, clear, bridge } = useStore();
  const [given, setGiven] = useState<Record<string, string>>(() => Object.fromEntries(flow.inputs.map(i => [i.name, flow.acts ? '' : text(i.example)]))), [show, setShow] = useState(false);
  // An empty field is asked about once. It may stay empty when the person says so with a second press, but not a choice or a list, and not all of them.
  const [sure, setSure] = useState(false), empty = flow.inputs.filter(i => !given[i.name]?.trim()), must = empty.some(i => i.list || i.options?.length) || empty.length === flow.inputs.length && !!empty.length;
  const start = () => {
    if (busy) return;
    if (empty.length && (must || !sure)) { setSure(!must); document.getElementById(`in-${empty[0].name}`)?.focus(); setAsked(true); return; }
    setAsked(false); setSure(false); void run(flow, given, show);
  };
  const [asked, setAsked] = useState(false), last = flow.acts && empty.length > 0 && flow.inputs.every(i => text(i.example));
  return (
    <form className="panel" onSubmit={e => { e.preventDefault(); start(); }}>
      {now?.ended ? <Ended run={now.ended} flow={flow} clear={() => clear(flow.name)} /> : null}
      {flow.inputs.map(i => <Field key={i.name} label={i.label || plain(i.name)} hint={i.list ? t('flow.list') : undefined}>
        {i.list ? <textarea id={`in-${i.name}`} rows={3} value={given[i.name] || ''} placeholder={text(i.example)} onChange={e => setGiven({ ...given, [i.name]: e.target.value })} />
          : <Answer id={`in-${i.name}`} value={given[i.name] || ''} options={i.options} hint={i.example ? t('flow.example', { value: said(i, t) }) : ''} set={v => setGiven({ ...given, [i.name]: v })} />}</Field>)}
      {last && <button type="button" className="link" onClick={() => setGiven(Object.fromEntries(flow.inputs.map(i => [i.name, given[i.name]?.trim() ? given[i.name] : text(i.example)])))}>{t('flow.last')}</button>}
      {!flow.inputs.length && <p className="quiet">{t('flow.empty')}</p>}
      <Again flow={flow} />
      {bridge.surface === 'desktop' && <Switch id="show" on={show} set={setShow} label={t('flow.watch')} />}
      {busy ? <Button look="main" className="wide" onClick={() => now && stop(now.run)}><Square size={16} />{t('flow.stop')}</Button>
        : <div className="wide">{asked && empty.length > 0 && <p className="note" role="alert">{t(must ? 'flow.fill' : 'flow.fill.or', { fields: names(empty) })}</p>}
          <Button type="submit" look="main" className="wide"><Play size={17} />{t('flow.run')}</Button></div>}
      {bridge.surface === 'web' && <p className="quiet">{t('web.table')}</p>}
    </form>
  );
}

/** What is still to fill in, by name. Of many only the first ones. */
const names = (of: FlowType['inputs']) => of.slice(0, 4).map(i => i.label || plain(i.name)).join(', ') + (of.length > 4 ? ` +${of.length - 4}` : '');

function Rows({ flow, now, busy, table, setTable, lists, looked }: { flow: FlowType; now?: Going; busy: boolean; table: Table | null; setTable: (t: Table | null) => void; lists: Schedule | null; looked: () => void }) {
  const t = useText(), { bridge, table: run, stop, clear } = useStore(), [error, setError] = useState(''), [columns, setColumns] = useState<Record<string, string>>({ ...table?.guess, ...table?.match }), [fixed, setFixed] = useState<Record<string, string>>(table?.fixed || {});
  const [guessed, setGuessed] = useState<Record<string, string>>(table?.guess || {}), [thinking, setThinking] = useState(false), asked = useRef(0);
  const [again, setAgain] = useState(false), [blanks, setBlanks] = useState(!!table?.blanks), [same, setSame] = useState<string[]>(Object.keys(table?.fixed || {})), [over, setOver] = useState(false), [matching, setMatching] = useState(false);
  /** What the names and the values leave open is asked of a small model, when there is a key. A choice that the person made in the meantime stays. */
  const think = async (seen: Table) => {
    const mine = ++asked.current, have = { ...seen.guess, ...seen.match };
    if (bridge.surface !== 'desktop' || flow.inputs.every(i => have[i.name])) return;
    setThinking(true);
    const more = await bridge.ask<Record<string, string>>('table.guess', { flow: flow.name, path: seen.path, columns: have }).catch(() => ({}));
    if (mine !== asked.current) return;
    setThinking(false); setGuessed(g => ({ ...more, ...g })); setColumns(c => ({ ...more, ...c })); setTable({ ...seen, guess: { ...more, ...seen.guess } });
  };
  const look = async (path: string) => {
    if (!path) return;
    setError('');
    try { const seen = await bridge.ask<Table>('table.look', { flow: flow.name, path }); setColumns({ ...seen.guess, ...seen.match }); setGuessed(seen.guess || {}); setTable(seen); clear(flow.name); void think(seen); } catch (e) { setError(e instanceof Error && e.message && !(e instanceof Problem && e.problem !== 'other') ? e.message : problemText(e, t)); }
  };
  // What was run is done now: the next button says how many are left.
  useEffect(() => {
    if (!table || !now?.ended?.rows) return;
    setAgain(false);
    bridge.ask<Table>('table.look', { flow: flow.name, path: table.path }).then(seen => setTable({ ...table, done: seen.done, ...(now.ended!.status === 'done' ? { match: { ...table.guess, ...table.match } } : {}) }), () => {});  // a guess that all rows went well with is none any more
  }, [now?.ended?.id]);
  const pick = async () => look(bridge.surface === 'desktop' ? await window.nightskill!.pickTable() : 'leads.csv');
  if (!table && (matching || lists)) return <div className="panel"><Match key={lists?.id} flow={flow.name} start={lists} back={() => { setMatching(false); looked(); }} done={path => { setMatching(false); looked(); void look(path); }} />{error && <p className="wrong" role="alert">{error}</p>}</div>;
  if (!table) return (
    <div className="panel">
      <button type="button" className={`drop ${over ? 'over' : ''}`} onClick={pick} onDragOver={e => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
        onDrop={e => { e.preventDefault(); setOver(false); const file = e.dataTransfer.files[0]; if (file) void look(window.nightskill ? window.nightskill.pathOf(file) : 'leads.csv'); }}>
        <FileSpreadsheet size={30} /><b>{t('table.pick')}</b><span>{t('table.drop')}</span></button>
      {error && <p className="wrong" role="alert">{error}</p>}
      {bridge.surface === 'desktop' && flow.acts && <button type="button" className="link" onClick={() => { setError(''); setMatching(true); }}>{t('match.link')}</button>}
      {now?.ended && <Ended run={now.ended} flow={flow} clear={() => clear(flow.name)} />}
    </div>);
  const isGuess = (name: string) => !!columns[name] && guessed[name] === columns[name] && !table.match[name];
  const empty = [...new Set(flow.inputs.filter(i => !(i.options?.length === 2 && i.options[0] === 'yes')).map(i => columns[i.name]))].filter(c => c && table.empty?.[c]);
  const open = flow.inputs.filter(i => !columns[i.name] && !(same.includes(i.name) && fixed[i.name])), missing = open.length > 0, left = again ? table.count : table.count - table.done;
  const start = (limit = 0) => run(flow, { path: table.path, columns: Object.fromEntries(Object.entries(columns).filter(([, c]) => c)), fixed: Object.fromEntries(Object.entries(fixed).filter(([k, v]) => !columns[k] && same.includes(k) && v)), blanks, again, limit });
  const ran = now && !now.ended && now.at > 2 ? (Date.now() - now.began) / now.at * (now.of - now.at) / 1000 : 0;
  return (
    <div className="panel">
      <div className="file"><FileSpreadsheet size={18} /><b>{table.name}</b><span>{t('table.count', { n: table.count })}</span><button type="button" className="link" disabled={busy} onClick={() => setTable(null)}>{t('table.other')}</button></div>
      {now?.ended && <Ended run={now.ended} flow={flow} clear={() => clear(flow.name)} />}
      {now && !now.ended && <div className="progress" role="status"><b>{t('table.progress', { at: now.at, of: now.of || '...' })}</b>{ran > 5 && <span>{t('table.left', { time: duration(ran, t) })}</span>}
        <i><u style={{ width: `${now.of ? now.at / now.of * 100 : 0}%` }} /></i>{now.failed.slice(-3).map(f => <small key={f.row}>{f.row}: {f.detail}</small>)}</div>}
      <h3>{t('table.match')}</h3>
      {flow.inputs.map(i => <Field key={i.name} label={i.label || plain(i.name)}>
        <select id={`col-${i.name}`} className={isGuess(i.name) ? 'guessed' : ''} value={columns[i.name] || (same.includes(i.name) ? '=' : '')} onChange={e => {
          const is = e.target.value === '=' ? '' : e.target.value;
          setSame(all => [...all.filter(n => n !== i.name), ...(e.target.value === '=' ? [i.name] : [])]); setColumns({ ...columns, [i.name]: is }); setTable({ ...table, match: { ...table.match, [i.name]: is } });
        }}>
          <option value="" disabled>{t('table.choose')}</option>{[...table.columns, ...table.joined || []].map(c => <option key={c}>{c}</option>)}<option value="=">{t('table.one')}</option></select>
        {!columns[i.name] && same.includes(i.name) && <Answer id={`fx-${i.name}`} label={`${i.label} ${t('table.fixed')}`} value={fixed[i.name] || ''} options={i.options} hint={said(i, t)} set={v => { setFixed({ ...fixed, [i.name]: v }); setTable({ ...table, fixed: { ...fixed, [i.name]: v } }); }} />}{isGuess(i.name) && <small>{t('table.guessed')}</small>}</Field>)}
      {thinking && <p className="quiet" role="status">{t('table.thinking')}</p>}
      <div className="scroll"><table><thead><tr>{table.columns.map(c => <th key={c}>{c}</th>)}</tr></thead><tbody>{table.rows.slice(0, 3).map((r, n) => <tr key={n}>{table.columns.map(c => <td key={c}>{r[c]}</td>)}</tr>)}</tbody></table></div>
      {table.done > 0 && <><p className="quiet">{t('table.done', { n: table.done })}</p><Switch id="again" on={again} set={setAgain} label={t('table.again')} /></>}
      <Again flow={flow} />
      {empty.length > 0 && <Switch id="blanks" on={blanks} set={is => { setBlanks(is); setTable({ ...table, blanks: is }); }} label={t('table.blanks')} hint={t(blanks ? 'table.blanks.on' : 'table.blanks.off', { columns: empty.map(c => `${c} (${table.empty![c]})`).join(', ') })} />}
      {!busy && !now?.ended && flow.inputs.some(i => isGuess(i.name)) && <p className="note">{t('table.check')}</p>}
      {busy ? <Button look="main" className="wide" onClick={() => now && stop(now.run)}><Square size={16} />{t('flow.stop')}</Button> : <div className="wide">
        {missing && !thinking && <p className="note">{t('table.open', { fields: names(open) })}</p>}<div className="buttons go">
        <Button look="main" disabled={missing || !left} onClick={() => start()}><Play size={17} />{left ? t('table.run', { n: left }) : t('table.all')}</Button>
        {left > 1 && <Button disabled={missing} onClick={() => start(1)}>{t('table.first')}</Button>}</div></div>}
    </div>
  );
}

function Times({ flow, all, set, table }: { flow: FlowType; all: Schedule[]; set: (s: Schedule[]) => void; table: Table | null }) {
  const [rows, setRows] = useState(!!table), matched = table ? { ...table.guess, ...table.match } : {}, ready = table && flow.inputs.every(i => matched[i.name] || table.fixed?.[i.name]);
  const t = useText(), { bridge, tell } = useStore(), [at, setAt] = useState('08:30'), [on, setOn] = useState<number[]>([0, 1, 2, 3, 4]);
  const [given, setGiven] = useState<Record<string, string>>(() => Object.fromEntries(flow.inputs.map(i => [i.name, text(i.example)]))), open = flow.inputs.filter(i => !given[i.name]?.trim());
  const send = async (command: string, more: object) => {
    try { set((await bridge.ask<Schedule[]>(command, { flow: flow.name, ...more })).filter(s => s.flow === flow.name)); return true; } catch (e) { tell(problemText(e, t)); return false; }
  };
  return (
    <div className="panel">
      {all.map(s => <div className="time" key={s.id}><b>{s.at}</b><span>{days(s.days, t)}{about(s) && <small>{s.lists?.second ? t('schedule.lists', { first: about(s), second: fileName(s.lists.second) }) : s.table ? t('schedule.table', { name: about(s) }) : about(s)}</small>}<small>{s.on ? t('schedule.next', { when: when(s.next, t.lang) }) : t('schedule.off')}</small>{s.missed && <small>{t('schedule.missed', { when: when(s.missed, t.lang) })}</small>}</span>
        <input type="checkbox" role="switch" aria-label={`${s.at} ${days(s.days, t)}`} checked={s.on} onChange={e => send('schedule.put', { ...s, schedule: s.id, on: e.target.checked })} />
        <button type="button" className="icon" aria-label={t('schedule.remove')} onClick={() => send('schedule.remove', { schedule: s.id })}><Trash2 size={16} /></button></div>)}
      <h3>{t('schedule.add')}</h3>
      <Field label={t('schedule.at')}><input id="time" type="time" value={at} onChange={e => setAt(e.target.value)} /></Field>
      <div className="days">{t.days.map((d, n) => <button key={d} type="button" aria-pressed={on.includes(n)} onClick={() => setOn(on.includes(n) ? on.filter(x => x !== n) : [...on, n].sort())}>{d}</button>)}</div>
      {flow.inputs.length > 0 && <h3>{t('schedule.values')}</h3>}
      {table && <Tabs label={t('schedule.values')} all={[['rows', table.lists?.length ? t('schedule.lists.both') : t('schedule.table', { name: table.name })], ['same', t('schedule.same')]]} now={rows ? 'rows' : 'same'} set={k => setRows(k === 'rows')} />}
      {flow.inputs.length > 0 && <p className="quiet">{table?.lists?.length && rows && ready ? t('schedule.lists.sub', { first: table.lists[0], second: table.lists[1] }) : t(!table ? 'schedule.pick' : !rows ? 'schedule.same' : ready ? 'schedule.table.sub' : 'problem.columns')}</p>}
      {!rows && flow.inputs.map(i => <Field key={i.name} label={i.label || plain(i.name)}><Answer id={`at-${i.name}`} value={given[i.name] || ''} options={i.options} hint="" set={v => setGiven({ ...given, [i.name]: v })} /></Field>)}
      {(!on.length || (!rows && open.length > 0)) && <p className="note">{!on.length ? t('schedule.days') : t('flow.fill', { fields: names(open) })}</p>}
      <Button look="main" className="wide" disabled={!at || !on.length || (rows ? !ready : open.length > 0)} onClick={async () => { if (await send('schedule.put', { at, days: on, ...(rows ? { table: table!.path, columns: Object.fromEntries(Object.entries(matched).filter(([, c]) => c)), given: table!.fixed || {}, blanks: !!table!.blanks } : { given }) })) count('schedule_set', { days: on.length }); }}>{t('schedule.add')}</Button>
      <p className="quiet">{t('schedule.note')}</p>
    </div>
  );
}

function Share({ flow }: { flow: FlowType }) {
  const t = useText(), { bridge, tell } = useStore(), [link, setLink] = useState(''), box = useRef<HTMLTextAreaElement>(null);
  return (
    <div className="panel"><p>{t('share.sub')}</p>
      {link ? <><textarea id="link" ref={box} readOnly rows={4} value={link} onFocus={e => e.target.select()} aria-label={t('flow.share')} />
        <Button look="main" className="wide" onClick={async () => { await copy(link); tell(t('share.copied')); }}><Copy size={16} />{t('share.copy')}</Button></>
        : <Button look="main" className="wide" onClick={async () => { try { setLink((await bridge.ask('share', { flow: flow.name })).link); count('flow_shared'); } catch (e) { tell(e instanceof Error && e.message ? e.message : problemText(e, t)); } }}>{t('share.make')}</Button>}
    </div>
  );
}
export const copy = (what: string) => window.nightskill ? window.nightskill.copy(what) : navigator.clipboard?.writeText(what).catch(() => {});

function Past({ flow }: { flow: FlowType }) {
  const t = useText(), { bridge } = useStore(), [runs, setRuns] = useState<Run[] | null>(null);
  useEffect(() => { bridge.ask<Run[]>('history', { flow: flow.name, limit: 30 }).then(setRuns, () => setRuns([])); }, [bridge, flow.name]);
  if (runs && !runs.length) return <div className="panel"><p className="quiet">{t('runs.none')}</p></div>;
  return <div className="panel past">{runs?.map(r => <Ended key={r.id + r.at} run={{ ...r, seconds: 0 }} flow={flow} />).map((e, n) => <div key={n}><small>{about(runs[n]) && <b>{about(runs[n])}. </b>}{when(runs[n].at, t.lang)}, {by(runs[n].by, t)}</small>{e}</div>)}</div>;
}
export const by = (who: string, t: T) => ['you', 'schedule', 'web'].includes(who) ? t(`run.by.${who}`) : who;

function Edit({ card, flow, change, close }: { card: Card; flow: FlowType; change: (c: Change[]) => Promise<boolean>; close: () => void }) {
  const t = useText(), sent = flow.cards.find(c => c.sends) || flow.cards[flow.cards.length - 1], [proof, setProof] = useState(''), checked = useMemo(() => flow.cards.some(c => c.kind === 'check'), [flow]);
  return (
    <div className="panel edit">
      <button type="button" className="link" onClick={close}><ArrowLeft size={15} />{t('edit.back')}</button>
      <h2>{cardTitle(card, t, flow)}</h2>
      {card.items.map(i => <EditItem key={`${i.step}-${i.read ?? ''}`} card={card} item={i} flow={flow} change={change} />)}
      {card === sent && !checked && !flow.cards.some(c => c.kind === 'read') && <form onSubmit={e => { e.preventDefault(); void change([{ do: 'check', step: card.steps[card.steps.length - 1], text: proof }]); }}>
        <Field label={t('edit.check')}><input id="proof" value={proof} placeholder={t('edit.check.hint')} onChange={e => setProof(e.target.value)} /></Field><Button type="submit" disabled={!proof.trim()}>{t('edit.check.add')}</Button></form>}
      {card.steps.length > 0 && card.kind !== 'fill' && <Button look="danger" onClick={async () => { if (await change(card.steps.slice().reverse().map(step => ({ do: 'remove', step })))) close(); }}><Trash2 size={16} />{t('edit.remove')}</Button>}
    </div>
  );
}

function EditItem({ card, item, flow, change }: { card: Card; item: Item; flow: FlowType; change: (c: Change[]) => Promise<boolean> }) {
  const t = useText(), input = flow.inputs.find(i => i.name === item.input), [value, setValue] = useState(text(input ? input.example : item.kind === 'tick' ? (item.on ? 'yes' : 'no') : item.value || '')), [label, setLabel] = useState(input?.label || item.label || '');
  if (secretItem(item) || item.kind === 'read' || ['click', 'press'].includes(item.kind)) return null;
  if (item.kind === 'open') return <form onSubmit={e => { e.preventDefault(); void change([{ do: 'url', step: item.step, value }]); }}><Field label={t('edit.url')}><input id={`u${item.step}`} value={value} onChange={e => setValue(e.target.value)} /></Field><Button type="submit">{t('edit.save')}</Button></form>;
  return (
    <form className="item" onSubmit={e => { e.preventDefault(); void change([input ? { do: 'label', input: input.name, label } : { do: 'value', step: item.step, value }]); }}>
      <b>{item.label || plain(item.input || '')}</b>
      <Tabs label={item.label || ''} all={[['ask', t('edit.ask')], ['same', t('edit.same')]]} now={input ? 'ask' : 'same'}
        set={k => { if (k === 'ask' && !input) void change([{ do: 'input', step: item.step, label: label || item.label }]); if (k === 'same' && input) void change([{ do: 'value', step: item.step, value: text(input.example) }]); }} />
      {input ? <Field label={t('edit.label')}><input id={`l${item.step}`} value={label} onChange={e => setLabel(e.target.value)} /></Field> : <Field label={t(item.kind === 'type' ? 'edit.value' : 'edit.choice')}><Answer id={`v${item.step}`} value={value} options={item.kind === 'tick' ? ['yes', 'no'] : item.options} hint="" set={setValue} /></Field>}
      <div className="buttons"><Button type="submit" disabled={input ? label === input.label : value === (item.kind === 'tick' ? (item.on ? 'yes' : 'no') : item.value)}>{t('edit.save')}</Button>
        {card.items.length > 1 && <Button look="danger" onClick={() => change([{ do: 'remove', step: item.step }])}><Trash2 size={15} />{t('edit.remove')}</Button>}</div>
    </form>
  );
}
