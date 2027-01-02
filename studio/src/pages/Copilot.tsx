import { useEffect, useState } from 'react';
import { Gauge } from 'lucide-react';
import { useStore } from '../store';
import { useText } from '../text';
import { Button, Switch } from '../ui';
import { DOCS } from '../site';
import { when } from '../words';
import type { Saved } from '../types';

/** 2.2M, or 2,2 Mn: short numbers in the language of the person. */
export const short = (n: number, lang: string) => new Intl.NumberFormat(lang, { notation: n >= 10_000 ? 'compact' : 'standard', maximumFractionDigits: n >= 1e6 ? 1 : 0 }).format(n);
export const usd = (n: number, lang: string) => new Intl.NumberFormat(lang, { style: 'currency', currency: 'USD', currencyDisplay: 'narrowSymbol', maximumFractionDigits: n >= 1 || !n ? 2 : n >= 0.01 ? 3 : 4 }).format(n);
export function perDay(sessions: Saved['sessions'], now = new Date()) {
  const days = [...Array(14)].map((_, k) => ({ day: new Date(now.getFullYear(), now.getMonth(), now.getDate() - 13 + k), sent: 0, less: 0 }));
  for (const s of sessions) { const d = days.find(x => x.day.toDateString() === new Date(s.at * 1000).toDateString()); if (d) { d.sent += s.tokens; d.less += s.not_sent; } }
  return days;
}

// The fourth and the fifth measurement, reports/runs/copilot*.json. A test compares these with the files.
export const MEASURED = { runs: 48, bugs: 16, alone: { usd: 0.223, solved: 38 }, with: { usd: 0.131, solved: 39 }, less: { features: 36, typescript: 31 } };

/** What a bug fix cost alone and with nightskill. */
export function Proof() {
  const t = useText(), m = MEASURED, less = Math.round(100 * (1 - m.with.usd / m.alone.usd));
  return <section className="proof"><h2>{t('copilot.proof', { part: less })}</h2><p>{t('copilot.proof.sub', { n: m.bugs })}</p>
    {(['alone', 'with'] as const).map(k => <div key={k} className={k === 'with' ? 'ours' : undefined}><span>{t(`copilot.proof.${k}`)}<small>{t('copilot.proof.solved', { n: m[k].solved, of: m.runs })}</small></span><i style={{ width: `${62 * m[k].usd / m.alone.usd}%` }} /><b>{usd(m[k].usd, t.lang)}</b></div>)}
    <p>{t('copilot.proof.more', m.less)}</p>
    <p><a href={`${DOCS}copilot/#what-came-out`} target="_blank" rel="noreferrer">{t('copilot.proof.how')}</a></p></section>;
}

/** On the web: the sessions stay on the computer, so here is what it does and how it is turned on there. */
export function CopilotOnWeb() {
  const t = useText();
  return <main className="copilot"><div className="with"><div><h1>{t('copilot.title')}</h1><p>{t('copilot.web')}</p></div><Gauge size={40} aria-hidden /></div><Proof />
    <section><h2>{t('copilot.start')}</h2><p>{t('copilot.start.app')}</p><p>{t('copilot.start.line')}</p><pre>{'uvx nightskill copilot check\nuv tool install nightskill\nnightskill copilot on'}</pre></section></main>;
}

/** What nightskill does beside your agents: what was not sent, what it found out, and what it put away. */
export function Copilot() {
  const t = useText(), { bridge, tell } = useStore(), [s, set] = useState<Saved | null>(null), [busy, setBusy] = useState(false);
  useEffect(() => { let gone = false; const look = () => bridge.ask<Saved>('copilot').then(x => { if (!gone) set(x); }, () => {}); void look(); const each = setInterval(look, 20_000); return () => { gone = true; clearInterval(each); }; }, [bridge]);
  // A switch moves at once. It takes a few seconds to read the sessions, and if something goes wrong it moves back.
  const ask = async (more: Record<string, unknown>, soon?: Partial<Saved>) => { const before = s; setBusy(true); if (soon && before) set({ ...before, ...soon }); try { set(await bridge.ask<Saved>('copilot', more)); } catch (e) { set(before); tell(e instanceof Error ? e.message : ''); } finally { setBusy(false); } };
  if (!s) return <main className="narrow"><p className="quiet">{t('loading')}</p></main>;
  const n = (x: number) => short(x, t.lang), agents = s.agents || [], away = [...s.away.tools, ...s.away.skills], since = s.sessions.filter(x => x.not_sent), used = since.reduce((a, x) => a + x.tokens, 0), days = perDay(s.sessions), top = Math.max(1, ...days.map(d => d.sent + d.less));
  const tiles: [string, string][] = [[t('copilot.used'), n(s.tokens)], [t('copilot.cost'), usd(s.usd, t.lang)], ...(away.length && s.after && s.before ? [[t('copilot.each'), t('copilot.was', { now: n(s.after), before: n(s.before) })], [t('copilot.least'), usd(s.usd_not_sent, t.lang)]] as [string, string][] : []), ...(s.on ? [[t('copilot.learning'), usd(s.learning_usd, t.lang)]] as [string, string][] : [])];
  return (
    <main className="copilot"><div className="with"><div><h1>{t('copilot.title')}</h1><p>{t('copilot.sub')}</p></div><Gauge size={40} aria-hidden /></div>
      {!s.there ? <p className="note">{t('copilot.missing')}</p> : <Switch id="copilot" on={s.on} set={on => { if (!busy) void ask({ what: on ? 'on' : 'off' }, { on }); }} label={t('copilot.on')} hint={t('copilot.on.sub', { names: agents.map(a => a.name).join(', ') }) + (s.on && agents.some(a => a.id === 'codex' && a.on && !a.heard) ? ` ${t('copilot.codex')}` : '')} />}
      {s.on && s.ahead && <Switch id="ahead" on={s.ahead.on} set={on => { if (!busy) void ask({ what: on ? 'ahead' : 'no-ahead' }, { ahead: { ...s.ahead!, on } }); }} label={t('copilot.ahead')} hint={t('copilot.ahead.sub') + (s.ahead.times ? ` ${t('copilot.ahead.so', { n: s.ahead.times, usd: usd(s.ahead.usd, t.lang), s: Math.round(s.ahead.seconds) })}` : '') + (s.right?.of ? ` ${t('copilot.right', { n: s.right.times, of: s.right.of })}` : '')} />}
      {s.on && <section className="big">{s.not_sent ? <><b>{n(s.not_sent)}</b><p>{t('copilot.saved', { part: Math.round(100 * s.not_sent / (used + s.not_sent)), n: since.length })}</p></> : <><b>{t(s.waiting ? 'copilot.learns' : 'copilot.ready')}</b><p>{t(s.waiting ? 'copilot.learns.sub' : 'copilot.ready.sub', { n: s.waiting })}</p></>}</section>}
      {!s.not_sent && <Proof />}
      <section className="tiles">{tiles.map(([name, value]) => <div key={name}><span>{name}</span><b>{value}</b></div>)}</section>
      {s.sessions.length > 0 && <section><h2>{t('copilot.days')}</h2><p className="two"><i />{t('copilot.sent')}<i className="less" />{t('copilot.notsent')}</p>
        <div className="perday">{days.map(d => { const text = `${d.day.toLocaleDateString(t.lang, { day: 'numeric', month: 'short' })}: ${n(d.sent)} ${t('copilot.sent')}, ${n(d.less)} ${t('copilot.notsent')}`; return <div key={+d.day} title={text} role="img" aria-label={text}><i className="less" style={{ height: `${100 * d.less / top}%` }} /><i style={{ height: `${100 * d.sent / top}%` }} /></div>; })}</div>
        <p className="ends"><span>{days[0].day.toLocaleDateString(t.lang, { day: 'numeric', month: 'short' })}</span><span>{days[13].day.toLocaleDateString(t.lang, { day: 'numeric', month: 'short' })}</span></p></section>}
      {s.projects.some(p => p.notes.length || p.remembers) && <section><h2>{t('copilot.notes')}</h2><p>{t('copilot.notes.sub')}</p>{s.projects.filter(p => p.notes.length || p.remembers).map(p => <div className="notes" key={p.path}><h3>{p.name}</h3>{!!p.remembers && <p>{t('copilot.remembers', { n: p.remembers.toLocaleString(t.lang) })}</p>}{p.notes.map(x => <div key={x}><span>{x}</span><Button look="quiet" disabled={busy} onClick={() => ask({ what: 'forget', project: p.path, note: x })}>{t('copilot.wrong')}</Button></div>)}</div>)}</section>}
      {away.length > 0 && <details className="more"><summary>{t('copilot.away', { n: away.length })}</summary><p>{t('copilot.away.sub')}</p><p className="names">{away.map(x => <code key={x}>{x}</code>)}</p></details>}
      {s.cache && <p className="note">{t(s.cache.holds === '5m' ? 'copilot.cache.5m' : 'copilot.cache.1h', { part: Math.round(100 * s.cache.less), n: s.cache.sessions })}</p>}
      {s.sessions.length > 0 && <section><h2>{t('copilot.sessions')}</h2><div className="sessions">{s.sessions.slice(0, 12).map(x => <div key={x.id}><b>{x.asked}</b><span>{n(x.tokens)}</span><small>{t('copilot.steps', { project: agents.length > 1 ? `${agents.find(a => a.id === x.agent)?.name || x.agent}, ${x.project}` : x.project, n: x.requests, when: when(new Date(x.at * 1000).toISOString(), t.lang) })}</small></div>)}</div></section>}
    </main>
  );
}
