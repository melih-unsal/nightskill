import { useState } from 'react';
import { AlarmClock, Bot, ClipboardList, Download, Laptop, MessageSquareText, MousePointerClick, Send, Table2 } from 'lucide-react';
import { useText } from '../text';
import { change, useSettings } from '../settings';
import { signInForApp, useAccount } from '../account';
import { go } from '../route';
import { Canvas } from '../Canvas';
import { Mascot } from '../Mascot';
import { Picture } from '../Picture';
import { Button, Tabs, problemText } from '../ui';
import { count, setAbout } from '../analytics';
import { sampleFlow } from '../demo';
import { when } from '../words';
import { isOpen, newer } from '../computers';
import { DOCS, SITE } from '../site';
import { PRIVACY } from './Settings';
import { Proof } from './Copilot';
import { GET_IT } from './Update';

// Set when a version is out: where the app can be had.
const GET = { windows: import.meta.env.VITE_GET_WINDOWS, mac: import.meta.env.VITE_GET_MAC, ubuntu: import.meta.env.VITE_GET_UBUNTU } as { windows?: string; mac?: string; ubuntu?: string };
const NEWEST: string = import.meta.env.VITE_APP_VERSION || '';
const HELP = `${DOCS}app/`, DEVELOPERS = `${DOCS}developers/`;

const here = /mac/i.test(navigator.platform || '') ? 'mac' : /linux/i.test(navigator.platform || '') && !/android/i.test(navigator.userAgent) ? 'ubuntu' : 'windows';

// An iPad says that it is a Mac, but no Mac has a touch screen.
export const onPhone = () => /android|iphone|ipad|ipod/i.test(navigator.userAgent) || (/mac/i.test(navigator.platform || '') && navigator.maxTouchPoints > 1);

/** On a phone: the link goes to the computer of the person, by whatever they send things with. */
function SendLink() {
  const t = useText(), [said, setSaid] = useState('');
  const send = async () => {
    if (navigator.share) {
      try { await navigator.share({ title: 'nightskill', url: SITE }); count('link_sent', { how: 'share' }); return; }
      catch (e) { if ((e as Error)?.name === 'AbortError') return; }
    }
    // The browser inside another app often cannot share.
    try { await navigator.clipboard.writeText(SITE); setSaid('web.send.copied'); count('link_sent', { how: 'copy' }); }
    catch { setSaid('web.send.type'); }
  };
  return <><div className="buttons"><Button look="main" className="large" onClick={send}><Send size={19} />{t('web.send')}</Button></div>
    <p className="open" role="status">{t(said || 'web.send.sub')}</p></>;
}

export function Get() {
  const t = useText();
  if (onPhone()) return <SendLink />;
  if (!GET.windows && !GET.mac && !GET.ubuntu) return <p className="note">{t('web.soon')}</p>;
  const all = ([['windows', GET.windows, t('web.windows')], ['mac', GET.mac, t('web.mac')], ['ubuntu', GET.ubuntu, t('web.ubuntu')]] as const).filter(x => x[1]);
  // The one for this computer comes first.
  all.sort((a, b) => Number(b[0] === here) - Number(a[0] === here));
  return <><div className="buttons">{all.map(([system, href, label], n) => <a key={system} className={`button large ${n ? '' : 'main'}`} href={href} onClick={() => count('download_clicked', { system })}><Download size={19} />{label}</a>)}</div>
    <p className="open"><a href={GET_IT}>{t('web.first')}</a></p></>;
}

export function Language() {
  const t = useText(), s = useSettings();
  return <Tabs label={t('set.language')} all={[['en', 'English'], ['tr', 'T\u00fcrk\u00e7e']]} now={s.lang} set={lang => change({ lang })} />;
}

/** The first page of the web app, for whoever is not signed in. */
export function Landing() {
  const t = useText(), me = useAccount(), [error, setError] = useState('');
  const jobs: [typeof Table2, string][] = [[Table2, 'web.job1'], [AlarmClock, 'web.job2'], [ClipboardList, 'web.job3']];
  const ways: [typeof Table2, string][] = [[MousePointerClick, 'web.way1'], [Bot, 'web.way2'], [MessageSquareText, 'web.way3']];
  const three = (all: typeof jobs) => <div>{all.map(([Icon, k]) => <article key={k}><Icon size={30} strokeWidth={1.8} /><h3>{t(k)}</h3><p>{t(`${k}.sub`)}</p></article>)}</div>;
  return (
    <main className="landing"><header><button type="button" className="brand" onClick={() => scrollTo(0, 0)}><Mascot size={40} awake /><b>nightskill</b></button>
        <a href={HELP}>{t('web.help')}</a><a href={DEVELOPERS}>{t('web.dev')}</a><Language />{me.state !== 'off' && <Button disabled={me.state !== 'out'} onClick={() => me.signIn().catch(e => setError(problemText(e, t)))}>{t('set.signin')}</Button>}</header>
      {error && <p className="wrong" role="alert">{error}</p>}
      <section className="first"><div><h1>{t('hello.title')}</h1><p className="lead">{t('web.lead')}</p><Get /><div className="buttons"><Button onClick={() => go('demo')}>{t('web.demo')}</Button><span>{t('web.free')}</span></div></div><Picture /></section>
      <section className="jobs teach"><h2>{t('web.ways')}</h2><p>{t('web.ways.sub')}</p>{three(ways)}</section>
      <section className="jobs"><h2>{t('web.jobs')}</h2>{three(jobs)}</section>
      <section className="picture"><h2>{t('web.steps')}</h2><p>{t('web.steps.sub')}</p><Canvas flow={sampleFlow()} trigger={{ kind: 'run', text: t('flow.start.run') }} lit={{ card: '', state: '' }} chosen="" /></section>
      <div className="coders"><h2>{t('web.coders')}</h2><p>{t('web.coders.sub')}</p><Proof /></div>
      <section className="promise"><h2>{t('web.promise')}</h2><p>{t('hello.p3')} {t('hello.p2')} <a href={PRIVACY}>{t('set.privacy.page')}</a></p></section>
      <section className="last-word"><h2>{t('web.ready')}</h2><Get /></section>
      <footer><a href={HELP}>{t('web.help')}</a><a href={DEVELOPERS}>{t('web.dev')}</a><a href={PRIVACY}>{t('set.privacy')}</a><a href="https://github.com/melih-unsal/nightskill">GitHub</a></footer></main>
  );
}

/** Which computers are there, above the flows. */
export function Computers({ newest = NEWEST }) {
  const t = useText(), me = useAccount();
  if (!me.computers.length) return <div className="empty"><b>{t('web.title')}</b><p>{t('web.none')}</p><Get /></div>;
  const old = me.computers.filter(c => newer(newest, c.version));
  return <><p className="computers">{me.computers.map(c => <span key={c.id} className={isOpen(c) ? 'on' : ''}><Laptop size={16} />{isOpen(c) ? t('web.on', { name: c.name }) : t('web.off', { name: c.name, when: when(new Date(c.seen).toISOString(), t.lang) })}</span>)}</p>
    {old.map(c => <p key={c.id} className="note">{t('up.old', { name: c.name, v: c.version, n: newest })} <a href={GET_IT}>{t('up.get')}</a></p>)}</>;
}

/** Signing in for the desktop app, in the browser of the person. */
export function Connect({ port, state }: { port?: string; state?: string }) {
  const t = useText(), me = useAccount(), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const ok = !!port && !!state && /^[\w-]{20,}$/.test(state);
  return <main className="narrow"><Language /><Mascot size={150} awake /><h1>{t('connect.title')}</h1><p>{t(ok ? 'connect.sub' : 'connect.wrong')}</p>
    {ok && <Button look="main" className="large" disabled={busy || me.state === 'loading' || me.state === 'off'} onClick={() => { setBusy(true); signInForApp(port!, state!).catch(e => { setError(problemText(e, t)); setBusy(false); }); }}>{t('set.signin')}</Button>}
    {error && <p className="wrong" role="alert">{error}</p>}</main>;
}

/** On the web nobody was asked yet, so nothing is counted until here. */
export function Consent() {
  const t = useText(), s = useSettings();
  if (s.share !== null) return null;
  const answer = (share: boolean) => { change({ share }); setAbout({ surface: 'web' }); if (share) count('app_opened', { first: true, how_heard: s.source }); };
  return <div className="survey" role="region" aria-label={t('set.help')}><b>{t('set.help')}</b><p><small>{t('set.help.sub')}</small> <a href={PRIVACY}>{t('set.privacy')}</a></p><div className="buttons"><Button onClick={() => answer(true)}>{t('ok.yes')}</Button><Button onClick={() => answer(false)}>{t('ok.no')}</Button></div></div>;
}
