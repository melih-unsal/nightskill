import { useEffect, useState } from 'react';
import { ChevronRight, Hand, MessageSquareText, Plus, Bot } from 'lucide-react';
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
import type { Flow, Run } from '../types';

export function Ways() {
  const t = useText();
  return (
    <div className="ways">
      <button type="button" className="way first" onClick={() => go('teach/show')}><Hand size={26} /><b>{t('teach.show')}</b><span>{t('teach.show.sub')}</span></button>
      <button type="button" className="way" onClick={() => go('agents')}><Bot size={26} /><b>{t('teach.agent')}</b><span>{t('teach.agent.sub')}</span></button>
      <button type="button" className="way" onClick={() => go('teach/say')}><MessageSquareText size={26} /><b>{t('teach.say')}</b><span>{t('teach.say.sub')}</span></button>
    </div>
  );
}

export function FlowRow({ flow }: { flow: Flow }) {
  const t = useText(), { going } = useStore(), now = going[flow.name], busy = now && !now.ended;
  return (
    <button type="button" className="flow" onClick={() => go(`flow/${encodeURIComponent(flow.name)}`)}>
      <span className="name"><b>{flow.title}</b><small>{siteName(flow.site)}</small></span>
      <Strip flow={flow} />
      <span className={`last ${busy ? 'running' : flow.last?.status || ''}`}>
        {busy ? (now.how === 'table' ? t('table.progress', { at: now.at, of: now.of || '...' }) : t('run.running'))
          : flow.last ? <>{flow.last.answer && flow.last.status === 'done' ? flow.last.answer : t(`run.${flow.last.status}`)}<small>{when(flow.last.at || '', t.lang)}</small></> : null}
      </span>
      <ChevronRight size={18} className="go" />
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
  const t = useText(), { flows, bridge, load, tell } = useStore(), [runs, setRuns] = useState<Run[]>([]), [adding, setAdding] = useState('');
  useEffect(() => { bridge.ask<Run[]>('history', { limit: 1000 }).then(setRuns, () => {}); }, [bridge, flows]);
  const add = async (sample: Sample) => {
    setAdding(sample.id);
    try {
      const made = await bridge.ask<Flow>('import.keep', { source: linkCode(sample.link[t.lang]) });
      count('flow_taken', { from: 'gallery' });
      await load();
      go(`flow/${encodeURIComponent(made.name)}`);
    } catch { tell(t('problem.other')); } finally { setAdding(''); }
  };
  const all = saved(runs, flows || []), samples = bridge.surface === 'desktop' ? GALLERY.filter(s => !flows?.some(f => f.shared && s.hosts.includes(f.site))) : [];
  return (
    <main className="home">
      <section className={bridge.surface === 'web' ? 'hero web' : 'hero'}><div><h1>{t(bridge.surface === 'web' ? 'web.title' : 'home.title')}</h1><p>{t(bridge.surface === 'web' ? 'web.sub' : 'home.sub')}</p></div><Mascot size={190} awake={!!flows?.length} /></section>
      {bridge.surface === 'web' ? <Computers /> : <Ways />}
      <section hidden={bridge.surface === 'web' && !flows?.length}>
        <div className="bar"><h2>{t('home.flows')}</h2>{all.times > 0 && <p className="saved">{t('home.runs', { n: all.times })}{all.seconds > 60 && <>, <b>{t('home.saved', { time: duration(all.seconds, t) })}</b></>}</p>}</div>
        {!flows ? <p className="quiet">{t('loading')}</p> : flows.length ? <div className="flows">{flows.map(f => <FlowRow key={f.name} flow={f} />)}</div>
          : <div className="empty"><b>{t('home.none')}</b><p>{t('home.none.sub')}</p><Button onClick={() => go('teach/show/practice')}>{t('home.practice')}</Button><small>{t('home.practice.sub')}</small></div>}
      </section>
      {samples.length > 0 && <section><div className="bar"><h2>{t('home.gallery')}</h2><p>{t('home.gallery.sub')}</p></div>
        <div className="samples">{samples.map(s => <article key={s.id}><b>{s.title[t.lang]}</b><span>{s.about[t.lang]}</span><small>{s.hosts[0]}</small><Button disabled={!!adding} onClick={() => add(s)}><Plus size={16} />{t('home.add')}</Button></article>)}</div></section>}
    </main>
  );
}
