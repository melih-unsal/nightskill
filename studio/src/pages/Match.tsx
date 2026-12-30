import { useState } from 'react';
import { ArrowLeft, Check, ChevronDown, FileSpreadsheet } from 'lucide-react';
import { useStore } from '../store';
import { useText } from '../text';
import { Button, Field, problemText } from '../ui';
import type { Matched, Payment } from '../types';

type Used = Record<'bank' | 'invoices', Record<string, string>>;
const PARTS = { bank: ['amount', 'payer', 'text', 'date'], invoices: ['number', 'customer', 'amount'] } as const, OPTIONAL = ['payer', 'text', 'date', 'customer'];

/** A bank list and a list of open invoices become one table. What is sure is on, and the rest waits for a person. */
export function Match({ done, back }: { done: (path: string) => void; back: () => void }) {
  const t = useText(), { bridge } = useStore(), [files, setFiles] = useState({ bank: '', invoices: '' }), [seen, setSeen] = useState<Matched | null>(null), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const [chosen, setChosen] = useState<Record<number, string[]>>({}), [without, setWithout] = useState<number[]>([]), [wide, setWide] = useState(0);  // `wide`: the payment whose list of all invoices is open. All of them at once are too many for a page.
  const money = (n: number) => n.toLocaleString(t.lang, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const look = async (now: typeof files, used?: Used) => {
    setFiles(now); setError('');
    if (!now.bank || !now.invoices) return;
    setBusy(true);
    try { setSeen(await bridge.ask<Matched>('match.look', { ...now, used })); setChosen({}); setWithout([]); } catch (e) { setError(problemText(e, t)); if (!used) setSeen(null); } finally { setBusy(false); }
  };
  const take = (what: 'bank' | 'invoices', path: string) => { if (path) void look({ ...files, [what]: path }); };
  const make = async () => {
    setBusy(true); setError('');
    try { done((await bridge.ask<{ path: string }>('match.make', { ...files, used: { bank: seen!.bank.used, invoices: seen!.invoices.used }, chosen, without })).path); } catch (e) { setError(problemText(e, t)); setBusy(false); }
  };
  const open = Object.fromEntries((seen?.open || []).map(i => [i.number, i])), all = seen ? seen.sure.length - without.length + Object.values(chosen).filter(c => c.length).length : 0;
  const name = (numbers: string[]) => numbers.map(n => `${n} (${money(open[n]?.due || 0)})`).join(' + ');
  const whose = (p: Payment, numbers: string[]) => [...new Set(numbers.map(n => open[n]?.customer))].filter(c => c && c.toLowerCase() !== p.payer.toLowerCase()).join(', ');
  const about = (p: Payment) => <><b>{p.payer || t('match.nobody')}</b><span>{money(p.amount)}{p.date && `, ${p.date}`}</span>{p.text && <small>{p.text}</small>}</>;
  return (
    <div className="matching">
      <button type="button" className="link" onClick={back}><ArrowLeft size={15} />{t('nav.back')}</button>
      <h3>{t('match.title')}</h3><p className="quiet">{t('match.sub')}</p>
      {(['bank', 'invoices'] as const).map(what => <button key={what} type="button" className="drop small" disabled={busy} onClick={async () => take(what, await window.nightskill!.pickTable())}
        onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); const file = e.dataTransfer.files[0]; if (file) take(what, window.nightskill!.pathOf(file)); }}>
        <FileSpreadsheet size={20} /><b>{t(`match.${what}`)}</b><span>{files[what].split(/[\\/]/).pop() || t(`match.${what}.sub`)}</span></button>)}
      {error && <p className="wrong" role="alert">{error}</p>}
      {seen && <details open={seen.missing.length > 0 || undefined}><summary>{t('table.match')}</summary>
        {(['bank', 'invoices'] as const).map(what => <section key={what}><b>{seen[what].name}</b>{PARTS[what].map(part => <Field key={part} label={t(`match.part.${what}.${part}`)}>
          <select value={seen[what].used[part] || ''} disabled={busy} onChange={e => {
            const used = { bank: { ...seen.bank.used }, invoices: { ...seen.invoices.used } };
            if (e.target.value) used[what][part] = e.target.value; else delete used[what][part];
            void look(files, used);
          }}><option value="" disabled={!OPTIONAL.includes(part)}>{t(OPTIONAL.includes(part) ? 'match.column.none' : 'table.choose')}</option>{seen[what].columns.map(c => <option key={c}>{c}</option>)}</select></Field>)}</section>)}</details>}
      {seen && !seen.missing.length && <>
        {seen.taken > 0 && <p className="quiet">{t('match.taken', { n: seen.taken })}</p>}
        {seen.before > 0 && <p className="quiet">{t('match.before', { n: seen.before })}</p>}
        {seen.none > 0 && <p className="quiet">{t('match.none', { n: seen.none })}</p>}
        {seen.sure.length > 0 && <details className="pays sure"><summary><Check size={17} />{t('match.sure', { n: seen.sure.length })}<ChevronDown size={17} /></summary>
          {seen.sure.map(p => <label key={p.row}><input type="checkbox" checked={!without.includes(p.row)} onChange={e => setWithout(e.target.checked ? without.filter(r => r !== p.row) : [...without, p.row])} />
            <span className="pay">{about(p)}<i>{name(p.pays)}{whose(p, p.pays) && `, ${whose(p, p.pays)}`}</i><small>{t(`match.sure.${p.why}`)}</small></span></label>)}</details>}
        {seen.ask.length > 0 && <section className="pays"><h3>{t('match.ask', { n: seen.ask.length })}</h3>
          {seen.ask.map(p => {
            const ways = p.others.slice(0, 3), now = chosen[p.row] || [], set = (to: string[]) => setChosen({ ...chosen, [p.row]: to }), own = now.length === 1 && !ways.some(w => w.join() === now.join());
            return <div className="pay" key={p.row}>{about(p)}<small>{t(`match.ask.${p.why}`)}</small>
              {ways.length > 0 && <div className="chips">{ways.map(w => <button key={w.join()} type="button" aria-pressed={now.join() === w.join()} onClick={() => set(now.join() === w.join() ? [] : w)}>{name(w)}{whose(p, w) && <small>{whose(p, w)}</small>}</button>)}</div>}
              <select aria-label={t('match.another', { who: p.payer || String(p.row) })} value={own ? now[0] : ''} onPointerDown={() => setWide(p.row)} onFocus={() => setWide(p.row)} onChange={e => set(e.target.value ? [e.target.value] : [])}>
                <option value="">{t(now.length && !own ? 'match.other' : 'match.leave')}</option>{seen.open.filter(i => wide === p.row ? i.due >= p.amount - .005 : own && i.number === now[0]).map(i => <option key={i.number} value={i.number}>{`${i.number}, ${i.customer}, ${money(i.due)}`}</option>)}</select></div>;
          })}</section>}
        {!seen.sure.length && !seen.ask.length && <p>{t('match.empty')}</p>}
        <Button look="main" className="wide" disabled={busy || !all} onClick={() => void make()}><FileSpreadsheet size={17} />{t('match.make', { n: all })}</Button>
        <p className="quiet">{t('match.next')}</p></>}
    </div>);
}
