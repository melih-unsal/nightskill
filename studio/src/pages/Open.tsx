import { useEffect, useState } from 'react';
import { useStore } from '../store';
import { useText } from '../text';
import { go } from '../route';
import { Back, Button, Field, problemText } from '../ui';
import { Canvas } from '../Canvas';
import { count } from '../analytics';
import type { Flow } from '../types';

/** The flow in a link is behind the #: "1.eJx...". A whole link, and only that part, are both fine. */
export const linkCode = (link: string) => { const m = link.trim().match(/(?:^|#)(\d+\.[A-Za-z0-9_-]+)$/); return m ? `https://nightskill.web.app/docs/share/#${m[1]}` : ''; };

export function Open({ code }: { code?: string }) {
  const t = useText(), { bridge, load } = useStore(), [link, setLink] = useState(''), [flow, setFlow] = useState<Flow | null>(null), [error, setError] = useState(''), source = linkCode(code || link);
  const look = async (from: string) => {
    setError('');
    if (!from) return setError(t('open.broken'));
    try { setFlow(await bridge.ask<Flow>('import.look', { source: from })); } catch { setError(t('open.broken')); }
  };
  useEffect(() => { if (code) void look(source); }, [code]); // eslint-disable-line
  return (
    <main className={flow ? '' : 'narrow'}>{!code && <Back to="teach" />}<h1>{t(flow || code ? 'open.title' : 'teach.link')}</h1>
      {flow ? <><h2>{flow.title}</h2><p>{t('open.sites', { sites: flow.hosts.join(', ') })} {flow.acts && `${t('flow.acts')}.`} {t('open.stranger')}</p>
        <div className="buttons"><Button look="main" onClick={async () => { try { const made = await bridge.ask<Flow>('import.keep', { source }); count('flow_taken', { from: 'link' }); await load(); go(`flow/${made.name}`); } catch (e) { setError(problemText(e, t)); } }}>{t('open.keep')}</Button><Button onClick={() => go('')}>{t('ok.no')}</Button></div>
        <div className="work alone"><Canvas flow={flow} trigger={{ kind: 'run', text: t('flow.start.run') }} lit={{ card: '', state: '' }} chosen="" /></div></>
        : <form className="big" onSubmit={e => { e.preventDefault(); void look(source); }}><Field label={t('open.paste')}><input id="paste" value={link} onChange={e => setLink(e.target.value)} autoComplete="off" /></Field><Button type="submit" look="main" disabled={!link.trim()}>{t('open.look')}</Button></form>}
      {error && <p className="wrong" role="alert">{error}</p>}
    </main>
  );
}
