import { useEffect, useState } from 'react';
import { Trash2 } from 'lucide-react';
import { useStore } from '../store';
import { DOCS } from '../site';
import { useText } from '../text';
import { change, useSettings } from '../settings';
import { useAccount } from '../account';
import { Button, Chips, Dialog, Field, Switch, Tabs, problemText } from '../ui';
import { Key } from './Key';
import { LookNow } from './Update';
import { count } from '../analytics';
import { siteName } from '../words';
import type { Login } from '../types';

export const PRIVACY = `${DOCS}privacy/`;

export function Settings() {
  const t = useText(), s = useSettings(), me = useAccount(), { bridge, tell } = useStore(), desktop = bridge.surface === 'desktop';
  const [app, setApp] = useState<Awaited<ReturnType<NonNullable<Window['nightskill']>['settings']>>>({ startAtLogin: false, key: '', version: '', platform: '', name: '' }), [logins, setLogins] = useState<Login[]>([]), [site, setSite] = useState(''), [waiting, setWaiting] = useState(false), [sure, setSure] = useState(false), [why, setWhy] = useState('');
  const [auto, setAuto] = useState<boolean | null>(null);
  useEffect(() => { bridge.ask<{ auto_repair: boolean | null }>('settings').then(x => setAuto(x.auto_repair), () => {}); }, [bridge, me.computers]);
  const loadLogins = () => bridge.ask<Login[]>('logins').then(setLogins, () => {});
  useEffect(() => { if (desktop) void window.nightskill!.settings().then(setApp); if (bridge.surface !== 'web') void loadLogins(); }, [bridge]); // eslint-disable-line
  return (
    <main className="narrow settings"><h1>{t('nav.settings')}</h1>
      <section><h2>{t('set.language')}</h2><Tabs label={t('set.language')} all={[['en', 'English'], ['tr', 'T\u00fcrk\u00e7e']]} now={s.lang} set={lang => change({ lang })} />
        <h2>{t('set.theme')}</h2><Tabs label={t('set.theme')} all={[['auto', t('set.theme.auto')], ['light', t('set.theme.light')], ['dark', t('set.theme.dark')]]} now={s.theme} set={theme => change({ theme })} />
        {desktop && <Switch id="atlogin" on={app.startAtLogin} set={async on => setApp(await window.nightskill!.settings({ startAtLogin: on }))} label={t('set.login')} hint={t('set.login.sub')} />}</section>
      {auto !== null && <section><h2>{t('repair.set')}</h2><Switch id="autorepair" on={auto} label={t('repair.auto')} hint={t('repair.auto.sub')} set={async on => {
        setAuto(on);
        try { setAuto((await bridge.ask('settings', { change: { auto_repair: on } })).auto_repair); } catch (e) { setAuto(!on); tell(problemText(e, t)); }
      }} /></section>}
      <section><h2>{t('set.account')}</h2>
        {me.state === 'off' ? <p className="quiet">{t('set.away')}</p> : me.state === 'in' ? <><p><b>{me.name}</b></p>
          {desktop && <Switch id="answers" on={s.answers} set={answers => change({ answers })} label={t('set.answers')} hint={t('set.answers.sub')} />}
          <div className="buttons"><Button onClick={me.signOut}>{t('set.signout')}</Button><Button look="danger" onClick={() => setSure(true)}>{t('set.delete')}</Button></div></>
          : <><p>{t('set.account.sub')}</p><Button look="main" disabled={me.state !== 'out'} onClick={() => me.signIn().catch(e => tell(problemText(e, t)))}>{me.state === 'waiting' ? t('set.signin.wait') : t('set.signin')}</Button></>}</section>
      {bridge.surface !== 'web' && <section>{app.key ? <><h2>{t('key.title')}</h2><p>{t('key.works', { provider: app.key, model: '' }).replace(/, $/, '')}</p>{app.keeps === false && <p className="note">{t('key.unsafe')}</p>}<Button look="danger" onClick={async () => { await window.nightskill!.forgetKey(); setApp({ ...app, key: '' }); }}>{t('key.forget')}</Button></> : desktop ? <Key saved={key => setApp({ ...app, key })} /> : <><h2>{t('key.title')}</h2><p>{t('key.sub')}</p></>}</section>}
      {bridge.surface !== 'web' && <section><h2>{t('set.logins')}</h2><p>{t('set.logins.sub')}</p>
        {logins.length ? <div className="logins">{logins.map(l => <div key={l.site + l.how}><b>{siteName(l.site)}</b><span>{l.how === 'session' ? t('set.logins.session') : l.user}</span><button type="button" className="icon" aria-label={t('schedule.remove')} onClick={async () => { await bridge.ask('login.remove', { site: l.site, how: l.how }); void loadLogins(); }}><Trash2 size={16} /></button></div>)}</div> : <p className="quiet">{t('set.logins.none')}</p>}
        {desktop && <form className="inline" onSubmit={async e => { e.preventDefault(); setWaiting(true); try { await bridge.ask('site.signin', { site: site.trim() }); setSite(''); void loadLogins(); } catch (x) { tell(problemText(x, t)); } finally { setWaiting(false); } }}>
          <Field label={t('set.logins.add')}><input id="site" value={site} placeholder="crm.example.com" onChange={e => setSite(e.target.value)} /></Field><Button type="submit" disabled={waiting || !site.includes('.')}>{waiting ? t('loading') : t('problem.signin')}</Button></form>}</section>}
      <section><h2>{t('set.privacy')}</h2><Switch id="help" on={s.share === true} set={share => { change({ share, asked: [...new Set([...s.asked, 'help'])] }); if (share) count('help_agreed', { when: 'settings' }); }} label={t('set.help')} hint={t('set.help.sub')} />
        {s.id && <p className="quiet">{t('set.number', { id: s.id })}</p>}
        <p><a href={PRIVACY} target="_blank" rel="noreferrer">{t('set.privacy.page')}</a></p></section>
      {app.version && <section><p className="quiet">nightskill, {t('set.about', { v: app.version })}</p><LookNow /></section>}
      {sure && <Dialog title={t('set.delete')} close={() => setSure(false)}><p>{t('set.delete.sure')}</p><p>{t('ask.leave')}</p><Chips label={t('ask.leave')} now={why} set={setWhy} all={['need', 'broken', 'hard', 'trust', 'missing'].map(k => [k, t(`ask.leave.${k}`)])} /><div className="buttons"><Button look="danger" onClick={() => { setSure(false); if (why) count('survey_answered', { question: 'leaving', answer: why }); me.remove().catch(e => tell(problemText(e, t))); }}>{t('ok.yes')}</Button><Button onClick={() => setSure(false)}>{t('ok.no')}</Button></div></Dialog>}
    </main>
  );
}
