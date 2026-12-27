import { useEffect, useState } from 'react';
import { ArrowUpCircle, X } from 'lucide-react';
import { useStore } from '../store';
import { DOCS } from '../site';
import { useText } from '../text';
import { Button } from '../ui';
import { count } from '../analytics';
import type { Newest } from '../types';

export const GET_IT = `${DOCS}app/#get-it`;

const start = () => { count('app_updated', { result: 'started' }); void window.nightskill!.update('start'); };

/** A new version, above every page of the desktop app. It is fetched and put in place after one click. */
export function Update() {
  const t = useText(), { bridge } = useStore(), [now, setNow] = useState<Newest>({ state: 'none', version: '' }), [later, setLater] = useState(''), desktop = bridge.surface === 'desktop';
  useEffect(() => {
    if (!desktop) return;
    void window.nightskill!.update().then(x => { setNow(x); if (x.fresh) count('app_updated', { result: 'done' }); });
    return bridge.on(e => {
      if (e.event !== 'update') return;
      setNow(e as unknown as Newest);
      if (['failed', 'hand'].includes(e.state)) count('app_updated', { result: e.state });
    });
  }, [bridge, desktop]);
  const { state, version: v } = now;
  if (state === 'none' && now.fresh) return <div className="update" role="status"><b>{t('up.done', { v: now.fresh })}</b><button type="button" className="icon" aria-label={t('ok.close')} onClick={() => setNow({ ...now, fresh: '' })}><X size={18} /></button></div>;
  if (['none', 'off'].includes(state) || (state === 'there' && later === v)) return null;
  return <div className="update" role="status">
    <b><ArrowUpCircle size={20} /><span>{t(`up.${state}`, { v, n: now.part ?? 0 })}</span></b>
    {state === 'getting' && <progress max={100} value={now.part ?? 0} aria-label={t('up.getting', { v, n: now.part ?? 0 })} />}
    {(state === 'there' || state === 'failed') && <Button onClick={start}>{t(state === 'there' ? 'up.go' : 'up.again')}</Button>}
    {state === 'failed' && <a href={GET_IT} target="_blank" rel="noreferrer">{t('up.page')}</a>}
    {state === 'there' && <Button look="quiet" onClick={() => setLater(v)}>{t('up.later')}</Button>}
  </div>;
}

/** In Settings, next to the version: looking now, and what was found, right there. The Store has its own way, so there it is not shown. */
export function LookNow() {
  const t = useText(), [state, setState] = useState(''), [said, setSaid] = useState(''), [found, setFound] = useState('');
  useEffect(() => { void window.nightskill!.update().then(x => setState(x.state)); }, []);
  if (!state || state === 'off') return null;
  const look = async () => {
    setSaid('loading');
    try {
      const now = await window.nightskill!.update('look');
      setFound(['there', 'failed'].includes(now.state) ? now.version : '');
      setSaid(now.state === 'none' ? 'up.newest' : '');
    } catch { setSaid('up.offline'); }
  };
  return <div className="buttons">{found ? <Button look="main" onClick={() => { setFound(''); start(); }}>{t('up.go')}</Button> : <Button disabled={said === 'loading'} onClick={look}>{t('up.look')}</Button>}
    <span role="status">{found ? t('up.there', { v: found }) : said && t(said)}</span></div>;
}
