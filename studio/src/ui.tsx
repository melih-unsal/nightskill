import { useEffect, useRef, useState, type ButtonHTMLAttributes, type ReactNode } from 'react';
import { ArrowLeft, X } from 'lucide-react';
import { has, useText, type T } from './text';
import { go } from './route';
import { Problem } from './types';

export function Button({ look = '', className = '', ...more }: ButtonHTMLAttributes<HTMLButtonElement> & { look?: '' | 'main' | 'quiet' | 'danger' }) {
  return <button type="button" className={`button ${look} ${className}`} {...more} />;
}
/** One page up: from a way to teach to all of them. */
export function Back({ to }: { to: string }) {
  const t = useText();
  return <button type="button" className="link up" onClick={() => go(to)}><ArrowLeft size={17} />{t('nav.back')}</button>;
}
export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return <label className="field"><span>{label}</span>{children}{hint && <small>{hint}</small>}</label>;
}
/** Where a value is given: a text, or one of those that the site offers. Yes and no are said in the language of the person. */
export function Answer({ id, value, set, options = [], hint, label }: { id: string; value: string; set: (value: string) => void; options?: string[]; hint: string; label?: string }) {
  const t = useText(), box = options.join() === 'yes,no', [own, setOwn] = useState(!!value && !options.includes(value));
  if (options.length < 2 || own) return <input id={id} value={value} placeholder={hint} onChange={e => set(e.target.value)} autoComplete="off" aria-label={label} autoFocus={own && !value} />;
  return <select id={id} value={value} aria-label={label} className={value ? '' : 'unset'} onChange={e => { if (e.target.value === '\n') { set(''); setOwn(true); } else set(e.target.value); }}>
    <option value="" disabled>{hint || t('answer.choose')}</option>{options.map((o, n) => <option key={n} value={o}>{box ? t(o === 'yes' ? 'card.yes' : 'card.no') : o}</option>)}{!box && <option value={'\n'}>{t('answer.other')}</option>}</select>;
}
export function Switch({ on, set, label, hint, id }: { on: boolean; set: (on: boolean) => void; label: string; hint?: string; id: string }) {
  return <label className="switch" htmlFor={id}><span>{label}{hint && <small>{hint}</small>}</span><input id={id} type="checkbox" role="switch" checked={on} onChange={e => set(e.target.checked)} /></label>;
}
export function Tabs<K extends string>({ all, now, set, label }: { all: [K, string][]; now: K; set: (k: K) => void; label: string }) {
  return <div className="tabs" role="tablist" aria-label={label}>{all.map(([k, text]) => <button key={k} type="button" role="tab" aria-selected={k === now} onClick={() => set(k)}>{text}</button>)}</div>;
}
export function Dialog({ close, title, className, children }: { close: () => void; title: string; className?: string; children: ReactNode }) {
  const box = useRef<HTMLDialogElement>(null), t = useText();
  useEffect(() => { const d = box.current!; if (!d.open) d.showModal?.(); }, []);
  return <dialog ref={box} className={className} onClose={close} onClick={e => { if (e.target === box.current) close(); }} aria-label={title}><div className="dialog">
    <header><h2>{title}</h2><button type="button" className="icon" aria-label={t('ok.close')} onClick={close}><X size={18} /></button></header>{children}</div></dialog>;
}
/** What went wrong, in the language of the person. */
export const problemText = (e: unknown, t: T) => {
  const kind = e instanceof Problem ? e.problem : typeof e === 'string' ? e : 'other';
  return has(`problem.${kind}`) ? t(`problem.${kind}`) : has(`key.${kind}`) ? t(`key.${kind}`) : t('problem.other');
};
export function Chips({ all, now, set, label }: { all: [string, string][]; now: string; set: (k: string) => void; label: string }) {
  return <div className="chips" role="group" aria-label={label}>{all.map(([k, text]) => <button type="button" key={k} aria-pressed={k === now} onClick={() => set(k)}>{text}</button>)}</div>;
}
