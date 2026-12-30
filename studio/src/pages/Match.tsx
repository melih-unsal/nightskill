import { Fragment, useEffect, useState } from 'react';
import { ArrowLeft, Check, ChevronDown, FileSpreadsheet, Plus, X } from 'lucide-react';
import { useStore } from '../store';
import { useText } from '../text';
import { Button, Field, Switch, problemText } from '../ui';
import { when } from '../words';
import type { Learned, Matched, Schedule, Value } from '../types';

const PARTS = { bank: ['amount', 'payer', 'text', 'date'], invoices: ['number', 'customer', 'amount'] } as const, OPTIONAL = ['payer', 'text', 'date', 'customer'], JUMPS = [10, 20, 40, 100, 0];
// What a person does about a row: choose one, look at the value, look in the program first, or make something that is not there yet.
const KIND: Record<string, string> = { jump: 'value', maybe: 'maybe', nobody: 'none', none: 'none' }, GROUPS = ['which', 'value', 'maybe', 'none'];
type Ask = { used?: unknown; kind?: string; again?: boolean };
type Shown = { row: number; title: string; side: string; more: string; why: string; pays: string[]; others: string[][]; news?: Value[]; learned?: Learned; kind: string };

/** Two lists become one table: each row of the first with what it belongs to in the second. What is sure is on, and the rest waits for a person. */
export function Match({ flow, done, back, start }: { flow: string; done: (path: string) => void; back: () => void; start?: Schedule | null }) {
  const t = useText(), { bridge } = useStore(), [files, setFiles] = useState({ first: '', second: '' }), [seen, setSeen] = useState<Matched | null>(null), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const [chosen, setChosen] = useState<Record<number, string[]>>({}), [without, setWithout] = useState<number[]>([]), [wide, setWide] = useState(0);  // `wide`: the row whose list of all choices is open. All of them at once are too many for a page.
  const [again, setAgain] = useState(false), [adds, setAdds] = useState<[string, string] | null>(null);
  const money = (n: number) => n.toLocaleString(t.lang, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const look = async (now: typeof files, more: Ask = {}) => {
    setFiles(now); setError('');
    if (!now.first || !now.second) return;
    setBusy(true);
    try { setSeen(await bridge.ask<Matched>('match.look', { ...now, flow, again, schedule: start?.id, ...more })); setChosen({}); setWithout([]); setAdds(null); } catch (e) { setError(problemText(e, t)); if (!more.used) setSeen(null); } finally { setBusy(false); }
  };
  useEffect(() => { const of = start?.lists; if (of?.first && of.second) void look({ first: of.first, second: of.second }, { kind: of.kind, used: of.used }); }, []);  // the lists of a schedule that left something to look at
  const listed = (pairs: [string, string][]) => ({ pairs, ...(seen?.kind === 'lists' && seen.watched?.length ? { jump: seen.jump } : {}) });
  const used = seen && (seen.kind === 'payments' ? { bank: seen.bank.used, invoices: seen.invoices.used } : listed(seen.pairs));
  const change = (more: Ask) => void look(files, { kind: seen!.kind, used, ...more });
  const take = (what: 'first' | 'second', path: string) => { if (path) { setAgain(false); void look({ ...files, [what]: path }, { again: false }); } };
  const make = async () => {
    setBusy(true); setError('');
    try { done((await bridge.ask<{ path: string }>('match.make', { ...files, flow, again, schedule: start?.id, kind: seen!.kind, used, chosen, without })).path); } catch (e) { setError(problemText(e, t)); setBusy(false); }
  };

  // Both kinds of lists, as the same few texts.
  const payments = seen?.kind === 'payments' ? seen : null, open: Record<string, { name: string; who: string; full: string; due: number }> = {}, what = (columns: string[]) => columns.join(', ');
  if (payments) for (const i of payments.open) open[i.number] = { name: `${i.number} (${money(i.due)})`, who: i.customer, full: `${i.number}, ${i.customer}, ${money(i.due)}`, due: i.due };
  else if (seen?.kind === 'lists') for (const i of seen.open) open[i.number] = { name: i.says.slice(0, 2).join(', '), who: i.says.slice(2, 4).filter(v => !i.was?.some(([now]) => now === v)).join(', '), full: i.says.join(', '), due: Infinity };
  const rows = (which: 'sure' | 'ask'): Shown[] => !seen ? [] : seen.kind === 'payments'
    ? seen[which].map(p => ({ ...p, kind: KIND[p.why] || 'which', title: p.payer || t('match.nobody'), side: `${money(p.amount)}${p.date && `, ${p.date}`}`, more: p.text, why: t(`match.${which}.${p.why}`) }))
    : seen[which].map(p => ({ ...p, kind: KIND[p.why] || 'which', title: p.says[0] || '', side: p.says[1] || '', more: p.says.slice(2).join(', '), why: which === 'ask' ? t(`match.rows.${p.why}`, { what: what(p.differs) }) : p.why === 'before' ? t('match.rows.before') : t('match.rows.same', { what: what(p.same) }) }));
  const sure = rows('sure'), ask = rows('ask'), all = sure.length - without.length + Object.values(chosen).filter(c => c.length).length;
  const groups = GROUPS.map(g => [g, ask.filter(p => p.kind === g)] as const).filter(([, some]) => some.length);
  const name = (numbers: string[]) => numbers.map(n => open[n]?.name).join(' + '), whose = (p: Shown, numbers: string[]) => [...new Set(numbers.map(n => open[n]?.who))].filter(c => c && c.toLowerCase() !== p.title.toLowerCase()).join(', ');
  // What a choice does to the numbers of its row: the price now and the new one.
  const becomes = (p: Shown, [n]: string[]) => seen?.kind !== 'lists' || !n ? '' : (p.news || []).map(([now, x], c) => {
    const [was, y] = seen.open[Number(n)]?.was?.[c] || ['', null];
    return x === null || y === null || x === y ? '' : t('match.becomes', { what: seen.changes![c], was, now }) + (y ? ` (${x > y ? '+' : ''}${((x - y) / Math.abs(y) * 100).toLocaleString(t.lang, { maximumFractionDigits: 1 })}%)` : '');
  }).filter(Boolean).join(', ');
  // Where a name was learned, for the day on which it looks wrong. Without it the row is asked about like any other.
  const forget = async (l: Learned) => { try { await bridge.ask('match.forget', { first: files.first, name: l.name, of: l.of }); change({}); } catch (e) { setError(problemText(e, t)); } };
  const learned = (l?: Learned) => l && <small className="learned">{!!l.row && `${t('match.learned', { when: when(l.at!, t.lang), row: l.row, list: l.list!, to: l.to })} `}<button type="button" className="link" disabled={busy} onClick={() => void forget(l)}>{t('match.forget')}</button></small>;
  const about = (p: Shown) => <><b>{p.title}</b><span>{p.side}</span>{p.more && <small>{p.more}</small>}</>;
  const pick = (label: string, value: string, columns: string[], set: (c: string) => void) => <select aria-label={label} value={value} disabled={busy} onChange={e => set(e.target.value)}><option value="" disabled>{t('table.choose')}</option>{columns.map(c => <option key={c}>{c}</option>)}</select>;
  return (
    <div className="matching">
      <button type="button" className="link" onClick={back}><ArrowLeft size={15} />{t('nav.back')}</button>
      <h3>{t('match.title')}</h3><p className="quiet">{t('match.sub')}</p>
      {(['first', 'second'] as const).map(what => <button key={what} type="button" className="drop small" disabled={busy} onClick={async () => take(what, await window.nightskill!.pickTable())}
        onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); const file = e.dataTransfer.files[0]; if (file) take(what, window.nightskill!.pathOf(file)); }}>
        <FileSpreadsheet size={20} /><b>{t(`match.${what}`)}</b><span>{files[what].split(/[\\/]/).pop() || t(`match.${what}.sub`)}</span></button>)}
      {error && <p className="wrong" role="alert">{error}</p>}
      {seen?.can && <Switch id="payments" on={!!payments} set={on => void look(files, { kind: on ? 'payments' : 'lists' })} label={t('match.payments')} hint={t('match.payments.sub')} />}
      {payments && <details open={payments.missing.length > 0 || undefined}><summary>{t('table.match')}</summary>
        {(['bank', 'invoices'] as const).map(what => <section key={what}><b>{payments[what].name}</b>{PARTS[what].map(part => <Field key={part} label={t(`match.part.${what}.${part}`)}>
          <select value={payments[what].used[part] || ''} disabled={busy} onChange={e => {
            const next = { bank: { ...payments.bank.used }, invoices: { ...payments.invoices.used } };
            if (e.target.value) next[what][part] = e.target.value; else delete next[what][part];
            change({ used: next });
          }}><option value="" disabled={!OPTIONAL.includes(part)}>{t(OPTIONAL.includes(part) ? 'match.column.none' : 'table.choose')}</option>{payments[what].columns.map(c => <option key={c}>{c}</option>)}</select></Field>)}</section>)}</details>}
      {seen?.kind === 'lists' && <details open={seen.missing.length > 0 || undefined}><summary>{t('match.pairs')}</summary>
        {seen.missing.length > 0 && <p>{t('match.pairs.none')}</p>}
        {[...seen.pairs, ...(adds || !seen.pairs.length ? [adds || ['', '']] : [])].map(([a, b], n) => {
          const set = (pair: [string, string]) => { if (!pair[0] || !pair[1]) return setAdds(pair); change({ used: listed(n < seen.pairs.length ? seen.pairs.map((p, m) => m === n ? pair : p) : [...seen.pairs, pair]) }); };
          return <div className="twins" key={`${n}${a}${b}`}>{pick(t('match.first'), a, seen.first.columns, c => set([c, b]))}<span>=</span>{pick(t('match.second'), b, seen.second.columns, c => set([a, c]))}
            <button type="button" className="icon" aria-label={t('match.pairs.drop')} title={t('match.pairs.drop')} disabled={busy || n >= seen.pairs.length} onClick={() => change({ used: listed(seen.pairs.filter((_, m) => m !== n)) })}><X size={16} /></button></div>;
        })}
        {!adds && seen.pairs.length > 0 && <button type="button" className="link" onClick={() => setAdds(['', ''])}><Plus size={15} />{t('match.pairs.add')}</button>}</details>}
      {seen && !seen.missing.length && <>
        {seen.kind === 'lists' && seen.strange && <p className="note" role="alert">{t('match.strange', { n: seen.strange[0], m: seen.strange[1] })}</p>}
        {seen.kind === 'lists' && !!seen.watched?.length && <Field label={t('match.jump', { what: what(seen.watched) })}><select value={seen.jump} disabled={busy} onChange={e => change({ used: { pairs: seen.pairs, jump: Number(e.target.value) } })}>
          {[...new Set([...JUMPS, seen.jump || 0])].map(n => <option key={n} value={n}>{t(n ? 'match.jump.from' : 'match.jump.never', { n })}</option>)}</select></Field>}
        {payments && payments.taken > 0 && <p className="quiet">{t('match.taken', { n: payments.taken })}</p>}
        {payments && payments.before > 0 && <p className="quiet">{t('match.before', { n: payments.before })}</p>}
        {payments && payments.none > 0 && <p className="quiet">{t('match.none', { n: payments.none })}</p>}
        {!payments && seen.before > 0 && <Switch id="again" on={again} set={on => { setAgain(on); change({ again: on }); }} label={t('match.again')} hint={t('match.again.sub', { n: seen.before })} />}
        {sure.length > 0 && <details className="pays sure"><summary><Check size={17} />{t('match.sure', { n: sure.length })}<ChevronDown size={17} /></summary>
          {sure.map(p => <label key={p.row}><input type="checkbox" checked={!without.includes(p.row)} onChange={e => setWithout(e.target.checked ? without.filter(r => r !== p.row) : [...without, p.row])} />
            <span className="pay">{about(p)}<i>{name(p.pays)}{whose(p, p.pays) && `, ${whose(p, p.pays)}`}</i>{becomes(p, p.pays) && <small className="becomes">{becomes(p, p.pays)}</small>}<small>{p.why}</small>{learned(p.learned)}</span></label>)}</details>}
        {ask.length > 0 && <section className="pays"><h3>{t('match.ask', { n: ask.length })}</h3>
          {groups.map(([group, some]) => <Fragment key={group}>{groups.length > 1 && <h4>{t(`match.group.${group}`, { n: some.length })}</h4>}{some.map(p => {
            const ways = p.others.slice(0, 3), now = chosen[p.row] || [], set = (to: string[]) => setChosen({ ...chosen, [p.row]: to }), own = now.length === 1 && !ways.some(w => w.join() === now.join()), least = payments ? payments.ask.find(q => q.row === p.row)!.amount - .005 : 0;
            return <div className="pay" key={p.row}>{about(p)}<small>{p.why}</small>{learned(p.learned)}
              {ways.length > 0 && <div className="chips">{ways.map(w => <button key={w.join()} type="button" aria-pressed={now.join() === w.join()} onClick={() => set(now.join() === w.join() ? [] : w)}>{name(w)}{whose(p, w) && <small>{whose(p, w)}</small>}{becomes(p, w) && <small className="becomes">{becomes(p, w)}</small>}</button>)}</div>}
              <select aria-label={t('match.another', { who: p.title || String(p.row) })} value={own ? now[0] : ''} onPointerDown={() => setWide(p.row)} onFocus={() => setWide(p.row)} onChange={e => set(e.target.value ? [e.target.value] : [])}>
                <option value="">{t(now.length && !own ? 'match.other' : 'match.leave')}</option>{Object.entries(open).filter(([n, i]) => wide === p.row ? i.due >= least : own && n === now[0]).map(([n, i]) => <option key={n} value={n}>{i.full}</option>)}</select>{own && becomes(p, now) && <small className="becomes">{becomes(p, now)}</small>}</div>;
          })}</Fragment>)}</section>}
        {!sure.length && !ask.length && <p>{t('match.empty')}</p>}
        <Button look="main" className="wide" disabled={busy || !all} onClick={() => void make()}><FileSpreadsheet size={17} />{t('match.make', { n: all })}</Button>
        <p className="quiet">{t('match.next')}</p></>}
    </div>);
}
