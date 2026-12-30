import type { Card, Flow, Item, Strange } from './types';
import type { T } from './text';

/** A card in a person's words: a short title, and the thing it is about. */
export function cardTitle(card: Card, t: T, flow: Flow): string {
  const first = card.items[0], label = pieces(first.label || '', flow).map(p => p.text).join('');
  switch (card.kind) {
    case 'open': return t('card.open', { site: siteName(first.host || '') });
    case 'fill': return card.items.length > 1 ? t('card.fill') : t(first.kind === 'choose' ? 'card.choose' : first.kind === 'tick' ? 'card.tick' : 'card.type', { label });
    case 'login': return t('card.login');
    case 'click': return named(card, flow) ? t('card.click.input') : t('card.click', { label: label || '...' });
    case 'press': return t('card.press', { key: first.value || '' });
    case 'read': return t('card.read', { names: (first.names || []).map(plain).join(', ') });
    case 'check': return t('card.check');
    case 'hover': return t('card.hover', { label });
    default: return t(`card.${card.kind}`);
  }
}

/** The input whose value is the whole name of what is clicked on. */
export function named(card: Card, flow: Flow): string {
  const all = card.kind === 'click' ? pieces(card.items[0].label || '', flow) : [];
  return all.length === 1 && all[0].input ? all[0].text : '';
}

export const plain = (name: string) => name.replace(/_/g, ' ');
export const siteName = (host: string) => host.replace(/^www\./, '').replace(/:\d+$/, '');

/** A text with inputs in it, in pieces: what is always the same, and what is asked for. */
export function pieces(text: string, flow: Flow): { text: string; input: boolean }[] {
  return text.split(/(<<\s*[\w.]+\s*(?:\|\s*\w+\s*)?>>)/).filter(Boolean).map(part => {
    const m = part.match(/^<<\s*([\w.]+)/);
    return m ? { text: flow.inputs.find(i => i.name === m[1])?.label || plain(m[1]), input: true } : { text: part, input: false };
  });
}

export const secretItem = (item: Item) => (item.input || '').startsWith('login.');

/** "3 minutes" and the like, in the language of the app. */
export function duration(seconds: number, t: T): string {
  if (seconds < 90) return t('time.seconds', { n: Math.max(1, Math.round(seconds)) });
  if (seconds < 5400) return t('time.minutes', { n: Math.round(seconds / 60) });
  return t('time.hours', { n: Math.round(seconds / 360) / 10 });
}

/** Why nothing of a list went in: how many rows do not fit, and the factor when they changed by the same one. `text`: how that is said where it stands. */
export const oddly = ([n, m, same, times]: NonNullable<Strange>, text: 'wait.strange' | 'match.strange', t: T): string =>
  t(text, { n, m }) + (same && times ? ` ${t('match.same', { n: same, times: times.toLocaleString(t.lang, { maximumSignificantDigits: 3 }) })}` : '');

export function when(iso: string, lang: string): string {
  const at = new Date(iso), now = new Date();
  if (isNaN(+at)) return '';
  const time = at.toLocaleTimeString(lang, { hour: '2-digit', minute: '2-digit' });
  if (at.toDateString() === now.toDateString()) return time;
  return `${at.toLocaleDateString(lang, { day: 'numeric', month: 'short' })} ${time}`;
}
/** What a run was about: the file of a table, or the first thing that was typed. */
export const about = (r: { table?: string; given?: Record<string, unknown> }) => r.table ? fileName(r.table) : String(Object.values(r.given || {}).find(v => typeof v === 'string' && v.trim()) || '').slice(0, 60);
export const fileName = (path: string) => path.split(/[\\/]/).pop() || path;
