import { useEffect, useRef, useState } from 'react';
import { Check, CornerDownLeft, FlaskConical, Globe, MousePointerClick, PencilLine, SquareCheck, Square } from 'lucide-react';
import { useStore } from '../store';
import { useText, type T } from '../text';
import { go } from '../route';
import { Back, Button, Field, Switch, problemText } from '../ui';
import { secretItem } from '../words';
import { Agents } from './Agents';
import { Mascot } from '../Mascot';
import { Practice, Ways } from './Home';
import { Key } from './Key';
import { count, siteKind, size } from '../analytics';
import type { Flow, Item } from '../types';

type Seen = { op: string; label: string };
const SIGNS: Record<string, typeof Globe> = { open: Globe, click: MousePointerClick, type: PencilLine, fill: PencilLine, choose: SquareCheck, tick: SquareCheck, press: CornerDownLeft, try: FlaskConical };
export function Steps({ seen }: { seen: Seen[] }) {
  const t = useText();
  return <ol className="seen">{seen.map((s, n) => { const Icon = SIGNS[s.op] || MousePointerClick; return <li key={n}><Icon size={16} />{s.op === 'secret' ? t('show.secret') : s.op === 'try' ? t('say.try') : s.label || s.op}</li>; })}</ol>;
}

export function Teach({ way, more }: { way?: string; more?: string }) {
  const t = useText(), { bridge } = useStore();
  if (bridge.surface === 'web') return <main className="narrow"><h1>{t('teach.title')}</h1><p>{t('teach.no.web')}</p><Mascot size={170} /></main>;
  if (way === 'show') return <Show practice={more === 'practice'} site={more === 'practice' ? '' : more} />;
  if (way === 'say') return <Say />;
  if (way === 'agent') return <Agents back />;
  return <main className="narrow"><h1>{t('teach.title')}</h1><Ways /><Practice /></main>;
}

const address = (text: string) => { const said = text.trim(); return !said ? '' : /^https?:\/\//i.test(said) ? said : `https://${said}`; };
const right = (text: string) => { try { return /^[\w-]+(\.[\w-]+)*$/.test(new URL(address(text)).hostname); } catch { return false; } };

/** After the first time: which of the values are other ones next time, and what the site says when it worked. */
function Next({ flow, set, proof }: { flow: Flow; set: (f: Flow) => void; proof: boolean }) {
  const t = useText(), { bridge, load, tell } = useStore(), [words, setWords] = useState(''), [added, setAdded] = useState('');
  const change = async (changes: object[]) => { try { set(await bridge.ask('change', { flow: flow.name, changes })); void load(); return true; } catch (e) { tell(problemText(e, t)); return false; } };
  const items = flow.cards.flatMap(c => c.kind === 'fill' ? c.items.filter(i => !secretItem(i)) : []), last = flow.cards.filter(c => c.steps.length).at(-1);
  const now = (i: Item) => { const input = flow.inputs.find(x => x.name === i.input), v = input ? String(input.example) : i.kind === 'tick' ? (i.on ? 'yes' : 'no') : i.value || ''; return { v, said: i.kind === 'tick' ? t(v === 'yes' ? 'card.yes' : 'card.no') : v }; };
  return <>
    {items.length > 0 && <section className="next"><h2>{t('next.title')}</h2><p>{t('next.sub')}</p>
      {items.map(i => <Switch key={i.step} id={`n${i.step}`} label={flow.inputs.find(x => x.name === i.input)?.label || i.label || ''} hint={now(i).said} on={!!i.input}
        set={on => void change([on ? { do: 'input', step: i.step, label: i.label } : { do: 'value', step: i.step, value: now(i).v }])} />)}</section>}
    {proof && last && (added ? <p className="note">{t('proof.added', { text: added })}</p> : <form className="next" onSubmit={async e => { e.preventDefault(); if (words.trim() && await change([{ do: 'check', step: last.steps[last.steps.length - 1], text: words }])) setAdded(words.trim()); }}>
      <h2>{t('proof.title')}</h2><p>{t('proof.sub')}</p><div className="buttons"><input id="proof" value={words} placeholder={t('edit.check.hint')} aria-label={t('proof.title')} onChange={e => setWords(e.target.value)} /><Button type="submit" disabled={!words.trim()}>{t('edit.check.add')}</Button></div></form>)}</>;
}

function Show({ practice, site = '' }: { practice: boolean; site?: string }) {
  const t = useText(), { bridge, load, tell } = useStore(), [title, setTitle] = useState(practice ? t('practice.name') : ''), [url, setUrl] = useState(site);
  const [phase, setPhase] = useState<'ask' | 'watch' | 'learn' | 'done'>('ask'), [seen, setSeen] = useState<Seen[]>([]), [error, setError] = useState(''), [made, setMade] = useState<{ flow: Flow; login: string; notes: string[]; checked: boolean } | null>(null);
  const stopping = useRef(false), names = useRef({ title, url });
  names.current = { title, url };
  const end = async () => {
    if (stopping.current) return;
    stopping.current = true;
    setPhase('learn');
    try {
      const got = await bridge.ask('record.stop', { title: names.current.title.trim() || names.current.url });
      count('teach_ended', { way: 'show', result: 'learned', steps: size(got.flow.cards.length), site_kind: siteKind(got.flow.site), checked: got.checked });
      setMade(got); setPhase('done'); void load();
    } catch (e) { count('teach_ended', { way: 'show', result: 'nothing' }); setError(e instanceof Error && e.message ? e.message : problemText(e, t)); setPhase('ask'); }
  };
  useEffect(() => bridge.on(e => {
    if (e.event !== 'record') return;
    if (e.status === 'event') setSeen(s => { const last = s[s.length - 1]; return last && last.op === e.op && last.label === e.label ? s : [...s, { op: e.op, label: e.label || '' }].slice(-30); });
    if ((e.status === 'done' || e.status === 'closed') && !e.signin) void end();
  }), [bridge]); // eslint-disable-line
  useEffect(() => () => { if (!stopping.current) void bridge.ask('record.cancel').catch(() => {}); }, [bridge]);
  const start = async (where: string) => {
    setError(''); setSeen([]); stopping.current = false; count('teach_started', { way: 'show' }); setPhase('watch');
    try { await bridge.ask('record.start', { url: where, language: t.lang }); } catch (e) { setPhase('ask'); setError(problemText(e, t)); }
  };
  if (phase === 'done' && made) return (
    <main className="narrow learned"><div className="with"><h1>{t('show.made')}</h1><Mascot size={110} awake /></div>
      {made.login && <p>{t(`show.login.${made.login}`)}</p>}{made.notes.map(n => <p key={n} className="note">{t(`show.note.${n}`)}</p>)}
      <Next flow={made.flow} set={flow => setMade({ ...made, flow })} proof={!made.checked && made.flow.acts} />
      <Button look="main" onClick={() => go(`flow/${made.flow.name}`)}>{t('say.open')}</Button></main>);
  if (phase !== 'ask') return (
    <main className="narrow watch"><div className="with"><div><h1>{phase === 'learn' ? t('loading') : t('show.now')}</h1><ol className="how"><li>{t('show.how1')}</li><li>{t('show.how2')}</li><li>{t('show.how3')}</li></ol></div><Mascot size={150} awake /></div>
      <h3>{t('show.seen')}</h3>{seen.length ? <Steps seen={seen} /> : <p className="quiet">{t('show.wait')}</p>}
      <div className="buttons"><Button look="main" disabled={phase === 'learn'} onClick={end}>{t('show.done')}</Button>
        <Button disabled={phase === 'learn'} onClick={async () => { stopping.current = true; await bridge.ask('record.cancel').catch(() => {}); count('teach_ended', { way: 'show', result: 'cancelled' }); setPhase('ask'); tell(t('run.stopped')); }}>{t('show.cancel')}</Button></div></main>);
  return (
    <main className="narrow"><Back to="teach" /><h1>{t(practice ? 'home.practice' : 'teach.show')}</h1><p>{t(practice ? 'home.practice.sub' : 'teach.show.sub')}</p>
      <form className="big" onSubmit={e => { e.preventDefault(); if (practice) void start('practice'); else if (right(url)) void start(url.trim()); }}>
        <Field label={t('show.name')}><input id="title" value={title} placeholder={t('show.name.hint')} onChange={e => setTitle(e.target.value)} maxLength={120} autoFocus={!practice} /></Field>
        {!practice && <Field label={t('show.where')}><input id="url" value={url} placeholder="crm.example.com" onChange={e => setUrl(e.target.value)} inputMode="url" autoComplete="off" spellCheck={false} /></Field>}
        {error && <p className="wrong" role="alert">{error}</p>}
        <div className="buttons">{practice ? <Button type="submit" look="main">{t('show.practice')}</Button> : <><Button type="submit" look="main" disabled={!right(url)}>{t('show.start')}</Button><Button look="quiet" onClick={() => start('practice')}>{t('show.practice')}</Button></>}</div>
      </form></main>
  );
}

function Say() {
  const t: T = useText(), { bridge, load, live, clearLive } = useStore(), [words, setWords] = useState(''), [phase, setPhase] = useState<'ask' | 'work' | 'done'>('ask'), [key, setKey] = useState(bridge.surface === 'demo' ? 'demo' : '');
  const [question, setQuestion] = useState(''), [error, setError] = useState(''), [end, setEnd] = useState<{ flow: Flow | null; had?: boolean; text: string; usd: number } | null>(null), here = useRef(true);
  useEffect(() => { here.current = true; if (bridge.surface === 'desktop') void window.nightskill!.settings().then(s => { setKey(s.key); if (!s.key) count('key_seen'); }); return () => { here.current = false; void bridge.ask('say.stop').catch(() => {}); }; }, [bridge]);
  useEffect(() => bridge.on(e => { if (e.event === 'said' && e.status === 'question') setQuestion(e.text); }), [bridge]);
  const start = async () => {
    setPhase('work'); setError(''); setEnd(null); setQuestion(''); clearLive(); count('teach_started', { way: 'say' });
    try {
      const got = await bridge.ask('say', { words });
      if (!here.current) return;
      if (got.stopped) return setPhase('ask');
      count('teach_ended', { way: 'say', result: got.flow && !got.had ? 'learned' : 'nothing' });
      setEnd(got); setPhase('done'); void load();
    } catch (e) { if (here.current) { setError(problemText(e, t)); setPhase('ask'); } }
  };
  const seen = live.filter(l => l.op !== 'connected' && l.op !== 'saved');
  return (
    <main className="narrow">{phase !== 'work' && <Back to="teach" />}<div className="with"><div><h1>{t('say.title')}</h1><p>{t('teach.say.sub')}</p></div>{phase === 'work' && <Mascot size={120} awake />}</div>
      {!key ? <Key saved={setKey} /> : <>
        <textarea id="words" className="words" rows={4} value={words} disabled={phase === 'work'} placeholder={t('say.hint')} aria-label={t('say.title')} onChange={e => setWords(e.target.value)} />
        <p className="quiet">{t('say.real')}</p>{error && <p className="wrong" role="alert">{error}</p>}
        {phase === 'work' ? <Button onClick={() => bridge.ask('say.stop')}><Square size={15} />{t('say.stop')}</Button> : <Button look="main" disabled={words.trim().length < 10} onClick={start}>{t('say.start')}</Button>}
        {(phase === 'work' || seen.length > 0) && phase !== 'ask' && <><h3>{phase === 'work' ? t('say.works') : t('show.seen')}</h3><Steps seen={seen} /></>}
        {question && <form className="question" onSubmit={e => { e.preventDefault(); void bridge.ask('say.reply', { text: String(new FormData(e.currentTarget).get('reply')) }); setQuestion(''); }}><p>{question}</p><input name="reply" aria-label={t('say.answer')} autoFocus /><Button type="submit" look="main">{t('say.send')}</Button></form>}
        {end && <div className="result">{end.flow ? <><h3><Check size={18} /> {t(end.had ? 'say.had' : 'say.learned', { title: end.flow.title })}</h3>{end.text && <p>{end.text}</p>}<Button look="main" onClick={() => go(`flow/${end.flow!.name}`)}>{t('say.open')}</Button></> : <><p>{t('say.noflow')}</p><p>{end.text}</p></>}{end.usd != null && <p className="quiet">{t(end.flow && !end.had ? 'say.cost' : 'say.asked', { usd: `$${end.usd.toFixed(end.usd < .01 ? 4 : 2)}` })}</p>}</div>}</>}
    </main>
  );
}
