import { useEffect, useState } from 'react';
import { useStore } from '../store';
import { useText } from '../text';
import { Button, Field, problemText } from '../ui';
import { count } from '../analytics';

const PAGES: [string, string][] = [['Anthropic', 'https://console.anthropic.com/settings/keys'], ['OpenAI', 'https://platform.openai.com/api-keys'], ['Google', 'https://aistudio.google.com/apikey']];

/** The key goes from here to the desktop app, which checks it and keeps it encrypted. The page forgets it at once. */
export function Key({ saved }: { saved: (about: string) => void }) {
  const t = useText(), { bridge, tell } = useStore(), [key, setKey] = useState(''), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  useEffect(() => { count('key_seen'); }, []);
  const save = async () => {
    setBusy(true); setError('');
    try {
      const got = await bridge.ask<{ provider: string; model: string }>('key.save', { key: key.trim() });
      count('key_checked', { provider: got.provider, result: 'works' });
      setKey(''); tell(t('key.works', got)); saved(got.provider);
    } catch (e) { count('key_checked', { result: (e as { problem?: string }).problem || 'other' }); setError(problemText(e, t)); } finally { setBusy(false); }
  };
  return (
    <form className="key" onSubmit={e => { e.preventDefault(); void save(); }}>
      <h2>{t('key.title')}</h2><p>{t('key.sub')}</p>
      <Field label={t('key.paste')}><input id="key" type="password" value={key} onChange={e => setKey(e.target.value)} autoComplete="off" spellCheck={false} /></Field>
      {error && <p className="wrong" role="alert">{error}</p>}
      <Button type="submit" look="main" disabled={busy || key.trim().length < 12}>{t('key.save')}</Button>
      <p className="links">{t('key.get')}: {PAGES.map(([name, url]) => <a key={name} href={url} target="_blank" rel="noreferrer">{name}</a>)}</p>
    </form>
  );
}
