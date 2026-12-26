import { useEffect, useState } from 'react';
import { Check } from 'lucide-react';
import { useText } from './text';
import { Mascot } from './Mascot';

const ROWS = [['Ada Park', 'ada@example.com', 'Park Studio'], ['Bo Lee', 'bo@example.com', 'Lee Foods'], ['Cy Roe', 'cy@example.com', 'Roe & Sons'], ['Di Fox', 'di@example.com', 'Fox Travel'], ['Eli Kaya', 'eli@example.com', 'Kaya Tools']];
const BEATS = 5; // three fields, the click on Save, and a moment to see it

/** What it does, in one look: a list goes into a web form row by row. */
export function Picture() {
  const t = useText(), [at, setAt] = useState(BEATS + 2), row = Math.floor(at / BEATS) % ROWS.length, beat = at % BEATS;
  useEffect(() => {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const clock = setInterval(() => { if (!document.hidden) setAt(n => (n + 1) % (ROWS.length * BEATS)); }, 620);
    return () => clearInterval(clock);
  }, []);
  const labels = t.lang === 'tr' ? ['Ad soyad', 'E-posta', '\u015eirket', 'Kaydet'] : ['Name', 'Email', 'Company', 'Save'];
  return (
    <figure className="show-off" role="img" aria-label={t('web.picture')}>
      <div className="sheet" aria-hidden="true"><header>customers.xlsx</header>{ROWS.map((r, n) => <div key={r[0]} className={n === row ? 'now' : n < row ? 'did' : ''}><i>{n < row ? <Check size={14} strokeWidth={3} /> : n + 1}</i><span>{r[0]}</span><span>{r[1]}</span></div>)}</div>
      <div className="site" aria-hidden="true"><Mascot size={132} awake /><header><i /><i /><i /><span>crm.example.com</span></header>
        {labels.slice(0, 3).map((l, n) => <p key={l} className={beat === n ? 'now' : ''}><small>{l}</small><b key={`${row} ${beat > n || beat === n}`}>{beat >= n ? ROWS[row][n] : ''}</b></p>)}
        <u className={beat >= 3 ? 'now' : ''}>{beat === 4 ? <Check size={18} strokeWidth={3} /> : labels[3]}</u></div>
      <figcaption>{t('web.sample')}</figcaption>
    </figure>
  );
}
