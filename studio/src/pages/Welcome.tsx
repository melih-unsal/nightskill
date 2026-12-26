import { useState } from 'react';
import { X } from 'lucide-react';
import { Mascot } from '../Mascot';
import { Button, Switch, Tabs } from '../ui';
import { useText } from '../text';
import { change, settings, useSettings } from '../settings';
import { count } from '../analytics';
import { useStore } from '../store';
import { PRIVACY } from './Settings';

const WHERE = ['friend', 'reddit', 'search', 'video', 'ai', 'other'];
export function Chips({ all, now, set, label }: { all: [string, string][]; now: string; set: (k: string) => void; label: string }) {
  return <div className="chips" role="group" aria-label={label}>{all.map(([k, text]) => <button type="button" key={k} aria-pressed={k === now} onClick={() => set(k)}>{text}</button>)}</div>;
}

/** The first start: what it is, the language, and whether it may count. Nothing is counted before the answer. */
export function Welcome() {
  const t = useText(), s = useSettings(), [share, setShare] = useState(false), [source, setSource] = useState(s.source);
  return (
    <main className="welcome"><div className="side"><Mascot size={260} awake /></div><div className="words">
      <Tabs label={t('set.language')} all={[['en', 'English'], ['tr', 'T\u00fcrk\u00e7e']]} now={s.lang} set={lang => change({ lang })} />
      <h1>{t('hello.title')}</h1><p className="lead">{t('hello.sub')}</p>
      <ul><li>{t('hello.p1')}</li><li>{t('hello.p2')}</li><li>{t('hello.p3')}</li></ul>
      <h3>{t('hello.where')}</h3><Chips label={t('hello.where')} all={WHERE.map(k => [k, t(`hello.where.${k}`)])} now={source} set={setSource} />
      <Switch id="help" on={share} set={setShare} label={t('set.help')} hint={t('set.help.sub')} />
      <div className="buttons"><Button look="main" className="large" onClick={() => {
        change({ welcomed: true, share, source });
        count('app_opened', { first: true, how_heard: source }); count('welcome_done', { how_heard: source });
      }}>{t('hello.start')}</Button><a href={PRIVACY} target="_blank" rel="noreferrer">{t('set.privacy.page')}</a></div></div></main>
  );
}

/** Two short questions after the first run that worked, in the corner: whoever has something to do goes on. */
export function Survey() {
  const t = useText(), { survey, askSurvey, tell } = useStore(), [how, setHow] = useState('');
  if (survey !== 'first') return null;
  const end = () => { askSurvey(''); change({ asked: [...settings().asked, 'first'] }); };
  return <div className="survey" role="region" aria-label={t('ask.first')}><header><b>{how ? t('ask.what') : t('ask.first')}</b><button type="button" className="icon" aria-label={t('ok.close')} onClick={end}><X size={16} /></button></header>
    {how ? <Chips label={t('ask.what')} now="" all={['crm', 'shop', 'office', 'social', 'self'].map(k => [k, t(`ask.${k}`)])} set={k => { count('survey_answered', { question: 'what', answer: k }); end(); tell(t('ask.thanks')); }} />
      : <Chips label={t('ask.first')} now="" all={['easy', 'ok', 'hard'].map(k => [k, t(`ask.${k}`)])} set={k => { count('survey_answered', { question: 'first', answer: k }); setHow(k); }} />}</div>;
}
