import { useEffect, useState } from 'react';
import { Copy, Plug } from 'lucide-react';
import { useStore } from '../store';
import { useText } from '../text';
import { go } from '../route';
import { Back, Button } from '../ui';
import { Mascot } from '../Mascot';
import { Steps } from './Teach';
import { copy } from './Flow';
import { count } from '../analytics';
import type { Agent } from '../types';

export function Agents({ back }: { back?: boolean }) {
  const t = useText(), { bridge, live, tell } = useStore(), [all, setAll] = useState<Agent[] | null>(null), [busy, setBusy] = useState(''), [fresh, setFresh] = useState<Agent | null>(null), [failed, setFailed] = useState(''), [other, setOther] = useState('');
  useEffect(() => { bridge.ask<Agent[]>('agents').then(setAll, () => setAll([])); }, [bridge]);
  const press = async (agent: Agent) => {
    setBusy(agent.id); setFailed('');
    try {
      const got = await bridge.ask<Agent>(agent.connected ? 'agent.disconnect' : 'agent.connect', { agent: agent.id });
      count('agent_connected', { agent: agent.id, result: agent.connected ? 'disconnected' : 'connected' });
      setFresh(agent.connected ? null : got);
      setAll(await bridge.ask<Agent[]>('agents'));
    } catch (e) { count('agent_connected', { agent: agent.id, result: 'failed' }); setFailed(t('agents.failed', { why: e instanceof Error ? e.message : '' })); setOther(await bridge.ask<string>('agent.text', { agent: agent.id }).catch(() => '')); } finally { setBusy(''); }
  };
  const example = t('agents.example', { site: 'crm.example.com' }), last = live[live.length - 1], here = all?.filter(a => a.there) || [], away = all?.filter(a => !a.there) || [];
  const row = (a: Agent) => <div className={`agent ${a.connected ? 'on' : ''}`} key={a.id}><Plug size={18} /><b>{a.label}</b>{a.connected && <span>{t('agents.connected')}</span>}
    <Button look={a.connected ? 'quiet' : a.there ? 'main' : ''} disabled={!!busy} onClick={() => press(a)}>{busy === a.id ? t('loading') : t(a.connected ? 'agents.disconnect' : 'agents.connect')}</Button></div>;
  return (
    <main className="narrow">{back && <Back to="teach" />}<div className="with"><div><h1>{t('agents.title')}</h1><p>{t('agents.sub')}</p></div><Mascot size={140} awake={!!last} /></div>
      {last && <section className="result"><h3>{t(last.op === 'saved' ? 'agents.live.saved' : 'agents.live', { agent: last.agent })}</h3><Steps seen={live.filter(l => !['connected', 'saved'].includes(l.op))} />{last.flow && <Button look="main" onClick={() => go(`flow/${last.flow}`)}>{last.label || last.flow}</Button>}</section>}
      {fresh && <section className="result"><p><b>{t(fresh.restart ? 'agents.restart' : 'agents.new', { name: fresh.label })}</b> {t('agents.try')}</p><blockquote>{example}</blockquote><Button onClick={() => { void copy(example); tell(t('agents.copied')); }}><Copy size={15} />{t('agents.copy')}</Button></section>}
      {failed && <p className="wrong" role="alert">{failed}</p>}
      {!all && <p className="quiet">{t('loading')}</p>}
      {here.length > 0 && <section><h2>{t('agents.here')}</h2><div className="agents">{here.map(row)}</div></section>}
      {away.length > 0 && <details className="more" open={!here.length}><summary>{t('agents.others')} ({away.length})</summary><div className="agents away">{away.map(row)}</div></details>}
      <section><h2>{t('agents.other')}</h2><p>{t('agents.other.sub')}</p>{other ? <><pre>{other}</pre><Button onClick={() => { void copy(other); tell(t('agents.copied')); }}><Copy size={15} />{t('agents.copy')}</Button></> : <Button onClick={async () => setOther(await bridge.ask<string>('agent.text'))}>{t('agents.show')}</Button>}</section>
    </main>
  );
}
