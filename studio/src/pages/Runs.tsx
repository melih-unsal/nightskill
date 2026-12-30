import { useEffect, useState } from 'react';
import { useStore } from '../store';
import { useText } from '../text';
import { go } from '../route';
import { Button } from '../ui';
import { about, when } from '../words';
import { by } from './Flow';
import type { Run } from '../types';

export function Runs() {
  const t = useText(), { bridge, flows, load } = useStore(), [runs, setRuns] = useState<Run[] | null>(null);
  useEffect(() => { bridge.ask<Run[]>('history', { limit: 200 }).then(setRuns, () => setRuns([])); }, [bridge, flows]);
  return (
    <main><div className="bar"><h1>{t('nav.runs')}</h1>{!!runs?.length && bridge.surface !== 'web' && <Button look="quiet" onClick={async () => { await bridge.ask('history.clear'); await load(); setRuns([]); }}>{t('runs.clear')}</Button>}</div>
      {runs && !runs.length && <p className="quiet">{t('runs.none')}</p>}
      <div className="runs">{runs?.map(r => {
        const there = flows?.some(f => f.name === r.flow), all = r.rows ? Object.values(r.rows).reduce((a, b) => a + b, 0) : 0;
        return <button type="button" key={r.id + r.at} disabled={!there} onClick={() => go(`flow/${r.flow}`)}>
          <i className={`dot ${r.status}`} /><b>{r.title}{about(r) && <em>{about(r)}</em>}</b><span>{r.rows && !all ? t(r.waiting ? 'wait.title' : 'run.nothing', { n: r.waiting || 0 }) : r.rows ? t('run.rows', { done: r.rows.done || 0, all }) : r.status === 'done' && r.answer ? <span className="short">{r.answer}</span> : t(`run.${r.status}`)}</span><small>{by(r.by, t)}, {when(r.at, t.lang)}</small></button>;
      })}</div>
    </main>
  );
}
