import { useEffect, useState } from 'react';
import { Check, ChevronRight, Clock, Eye, Link as LinkIcon, MessageSquareText, Plus, Bot, Wrench } from 'lucide-react';
import { useStore } from '../store';
import { useText } from '../text';
import { go } from '../route';
import { Mascot } from '../Mascot';
import { Strip } from '../Canvas';
import { Button } from '../ui';
import { duration, siteName, when } from '../words';
import { count } from '../analytics';
import { linkCode } from './Open';
import { Computers } from './Web';
import { GALLERY, type Sample } from '../gallery';
import type { Flow, Run, Schedule } from '../types';

/** Where a new flow begins. Showing it is the way for most people, so that is a form that is ready to be filled in, and the others are below it. */
export function Ways() {
  const t = useText(), [url, setUrl] = useState('');
  return (
    <div className="ways">
      <form className="show" onSubmit={e => { e.preventDefault(); go(url.trim() ? `teach/show/${encodeURIComponent(url.trim())}` : 'teach/show'); }}><div><h2>{t('teach.show')}</h2><p>{t('teach.show.sub')}</p>
        <label htmlFor="where">{t('home.where')}</label><div className="go"><input id="where" value={url} onChange={e => setUrl(e.target.value)} placeholder="crm.example.com" inputMode="url" autoComplete="off" spellCheck={false} /><Button type="submit" look="main">{t('hello.start')}</Button></div></div><Mascot size={170} awake /></form>
      <h3>{t('home.other')}</h3>
      <button type="button" className="way" onClick={() => go('teach/agent')}><Bot size={24} /><b>{t('teach.agent')}</b><span>{t('teach.agent.sub')}</span></button>
      <button type="button" className="way" onClick={() => go('teach/say')}><MessageSquareText size={24} /><b>{t('teach.say')}</b><span>{t('teach.say.sub')}</span></button>
      <button type="button" className="way" onClick={() => go('open')}><LinkIcon size={24} /><b>{t('teach.link')}</b><span>{t('teach.link.sub')}</span></button>
    </div>
  );
}

export function Practice() {
  const t = useText();
  return <div className="empty"><div><b>{t('home.none')}</b><p>{t('home.practice.sub')}</p></div><Button onClick={() => go('teach/show/practice')}>{t('home.practice')}</Button></div>;
}

export function FlowCard({ flow, next = '', waits = 0 }: { flow: Flow; next?: string; waits?: number }) {
  const t = useText(), { going } = useStore(), now = going[flow.name], busy = now && !now.ended;
  return (
    <button type="button" className="flow" onClick={() => go(`flow/${encodeURIComponent(flow.name)}`)}>
      <Strip flow={flow} /><b>{flow.title}</b><small>{siteName(flow.site)}</small>{next && <small className="planned"><Clock size={14} />{t('schedule.next', { when: when(next, t.lang) })}</small>}
      <span className={`last ${busy ? 'running' : flow.last?.status || ''}`}>
        {busy ? (now.how === 'table' ? t('table.progress', { at: now.at, of: now.of || '...' }) : t('run.running'))
          : flow.repair ? <b className="look"><Wrench size={15} />{t(flow.repair.kind === 'answer' ? 'answer.card' : 'repair.card')}</b> : waits ? <b className="look"><Eye size={15} />{t('wait.title', { n: waits })}</b> : flow.last ? <>{flow.last.answer && flow.last.status === 'done' ? <span className="short">{flow.last.answer}</span> : t(`run.${flow.last.status}`)}<small>{when(flow.last.at || '', t.lang)}</small></> : <small>{t('flow.never')}</small>}
        <ChevronRight size={18} className="go" /></span>
    </button>
  );
}

/** How long the same clicking would have taken: the time that the person needed, once for each time that it ran. */
export function saved(runs: Run[], flows: Flow[]) {
  let seconds = 0, times = 0;
  for (const run of runs) {
    const n = run.rows ? run.rows.done || 0 : run.status === 'done' ? 1 : 0;
    times += n;
    seconds += n * (flows.find(f => f.name === run.flow)?.seconds || 0);
  }
  return { seconds, times };
}

export function Home() {
  const t = useText(), { flows, bridge, load, tell } = useStore(), [runs, setRuns] = useState<Run[]>([]), [adding, setAdding] = useState(''), [planned, setPlanned] = useState<Schedule[]>([]);
  useEffect(() => { bridge.ask<Run[]>('history', { limit: 1000 }).then(setRuns, () => {}); }, [bridge, flows]);
  useEffect(() => { bridge.ask<Schedule[]>('schedule').then(setPlanned, () => {}); }, [bridge, flows]);
  const nextOf = (f: Flow) => planned.filter(s => s.flow === f.name && s.on && s.next).map(s => s.next || '').sort()[0];
  const add = async (sample: Sample) => {
    setAdding(sample.id);
    try {
      const made = await bridge.ask<Flow>('import.keep', { source: linkCode(sample.link[t.lang]) });
      count('flow_taken', { from: 'gallery' });
      await load();
      go(`flow/${encodeURIComponent(made.name)}`);
    } catch { tell(t('problem.other')); } finally { setAdding(''); }
  };
  const all = saved(runs, flows || []), samples = bridge.surface === 'desktop' ? GALLERY : [];
  const taken = (s: Sample) => flows?.find(f => f.shared && f.name.replace(/-\d+$/, '') === s.id && s.hosts.includes(f.site));  // it stays here after that, and leads to the flow
  const web = bridge.surface === 'web', some = !!flows?.length;
  return (
    <main className="home">
      <header className="top"><div><h1>{t(web ? 'web.title' : some ? 'home.flows' : 'home.title')}</h1>
        {web ? <p>{t('web.sub')}</p> : some ? all.times > 0 && <p className="saved">{t('home.runs', { n: all.times })}{all.seconds > 60 && <>, <b>{t('home.saved', { time: duration(all.seconds, t) })}</b></>}</p> : <p>{t('home.sub')}</p>}</div>{web && !some && <Mascot size={130} />}</header>
      {web && <Computers />}
      {!flows ? <p className="quiet">{t('loading')}</p> : some && <div className="flows">{flows.map(f => <FlowCard key={f.name} flow={f} next={nextOf(f)} waits={planned.find(s => s.flow === f.name && !!s.waiting)?.waiting} />)}</div>}
      {!web && flows && <section>{some && <h2>{t('home.new')}</h2>}<Ways /></section>}
      {!web && flows && !some && <Practice />}
      {samples.length > 0 && <section><div className="bar"><h2>{t('home.gallery')}</h2><p>{t('home.gallery.sub')}</p></div>
        <div className="samples">{samples.map(s => { const has = taken(s); return <article key={s.id}><b>{s.title[t.lang]}</b><span>{s.about[t.lang]}</span><small>{s.hosts[0]}</small>
          {has ? <div className="has"><Button onClick={() => go(`flow/${encodeURIComponent(has.name)}`)}>{t('home.open')}</Button><span><Check size={15} />{t('home.has')}</span></div>
            : <Button disabled={!!adding || !flows} onClick={() => add(s)}><Plus size={16} />{t('home.add')}</Button>}</article>; })}</div></section>}
    </main>
  );
}
