import { useState } from 'react';
import { Download, Laptop } from 'lucide-react';
import { useText } from '../text';
import { change, useSettings } from '../settings';
import { signInForApp, useAccount } from '../account';
import { go } from '../route';
import { Canvas } from '../Canvas';
import { Mascot } from '../Mascot';
import { Button, Tabs, problemText } from '../ui';
import { count, setAbout } from '../analytics';
import { sampleFlow } from '../demo';
import { when } from '../words';
import { isOpen } from '../computers';
import { PRIVACY } from './Settings';

// Set when a version is out: where the app can be had.
const GET: { windows?: string; mac?: string } = { windows: import.meta.env.VITE_GET_WINDOWS, mac: import.meta.env.VITE_GET_MAC };
const OPEN = 'https://melih-unsal.github.io/nightskill/app/#get-it';

export function Get() {
  const t = useText();
  if (!GET.windows && !GET.mac) return <p className="note">{t('web.soon')}</p>;
  return <><div className="buttons">{GET.windows && <a className="button main" href={GET.windows} onClick={() => count('download_clicked', { system: 'windows' })}><Download size={18} />{t('web.windows')}</a>}
    {GET.mac && <a className="button" href={GET.mac} onClick={() => count('download_clicked', { system: 'mac' })}><Download size={18} />{t('web.mac')}</a>}</div><p className="open"><a href={OPEN}>{t('web.first')}</a></p></>;
}

export function Language() {
  const t = useText(), s = useSettings();
  return <Tabs label={t('set.language')} all={[['en', 'English'], ['tr', 'T\u00fcrk\u00e7e']]} now={s.lang} set={lang => change({ lang })} />;
}

/** The first page of the web app, for whoever is not signed in. */
export function Landing() {
  const t = useText(), me = useAccount(), [error, setError] = useState('');
  return (
    <main className="landing"><header><button type="button" className="brand"><Mascot size={40} awake /><b>nightskill</b></button><Language /></header>
      <section className="first"><div><h1>{t('hello.title')}</h1><p className="lead">{t('hello.sub')}</p><Get />
        <div className="buttons"><Button look={GET.windows ? undefined : 'main'} onClick={() => go('demo')}>{t('web.demo')}</Button>{me.state !== 'off' && <Button disabled={me.state !== 'out'} onClick={() => me.signIn().catch(e => setError(problemText(e, t)))}>{t('set.signin')}</Button>}</div>
        {error && <p className="wrong" role="alert">{error}</p>}</div><Mascot size={300} /></section>
      <section className="picture"><Canvas flow={sampleFlow()} trigger={{ kind: 'run', text: t('flow.start.run') }} lit={{ card: '', state: '' }} chosen="" /></section>
      <section className="three"><div><b>{t('teach.show')}</b><p>{t('teach.show.sub')}</p></div><div><b>{t('teach.agent')}</b><p>{t('teach.agent.sub')}</p></div><div><b>{t('teach.say')}</b><p>{t('teach.say.sub')}</p></div></section>
      <section className="promise"><h2>{t('web.promise')}</h2><p>{t('hello.p3')} {t('hello.p2')}</p><p><a href={PRIVACY}>{t('set.privacy.page')}</a> <a href="https://github.com/melih-unsal/nightskill">GitHub</a></p></section></main>
  );
}

/** Which computers are there, above the flows. */
export function Computers() {
  const t = useText(), me = useAccount();
  if (!me.computers.length) return <div className="empty"><b>{t('web.title')}</b><p>{t('web.none')}</p><Get /></div>;
  return <p className="computers">{me.computers.map(c => <span key={c.id} className={isOpen(c) ? 'on' : ''}><Laptop size={16} />{isOpen(c) ? t('web.on', { name: c.name }) : t('web.off', { name: c.name, when: when(new Date(c.seen).toISOString(), t.lang) })}</span>)}</p>;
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
  return <div className="survey" role="region" aria-label={t('set.help')}><b>{t('set.help')}</b><p><small>{t('set.help.sub')}</small> <a href={PRIVACY}>{t('set.privacy')}</a></p><div className="buttons"><Button look="main" onClick={() => answer(true)}>{t('ok.yes')}</Button><Button onClick={() => answer(false)}>{t('ok.no')}</Button></div></div>;
}
