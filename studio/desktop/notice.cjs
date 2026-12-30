// Said by the system when a flow that ran by itself did not work, and nobody looks at the app.
const WORDS = { en: ['{title} stopped', 'The site changed a button. Shall I repair the step?', 'The answer is somewhere else on the page. Show me where?', 'It did not work when it ran by itself. Click to see why.', '{title}: rows wait for you', 'Not sure about: {n}. Click to look at them.', '{title}: rows still wait for you', 'Waiting for two days or more: {n}. They are not entered until you look at them.', '{title}: nothing was entered', 'Too many rows of the new list do not fit: {n} of {m}. Click to look at it.'], tr: ['{title} durdu', 'Site bir d\u00fc\u011fmeyi de\u011fi\u015ftirmi\u015f. Ad\u0131m\u0131 onaray\u0131m m\u0131?', 'Cevap sayfada ba\u015fka bir yerde. Yerini g\u00f6sterir misin?', 'Kendi kendine \u00e7al\u0131\u015f\u0131rken olmad\u0131. Nedenini g\u00f6rmek i\u00e7in t\u0131kla.', '{title}: seni bekleyen sat\u0131rlar var', 'Emin olamad\u0131klar\u0131m: {n}. Bakmak i\u00e7in t\u0131kla.', '{title}: sat\u0131rlar h\u00e2l\u00e2 seni bekliyor', '\u0130ki g\u00fcn ya da daha uzun s\u00fcredir bekleyen: {n}. Sen bakmadan girilmezler.', '{title}: hi\u00e7bir \u015fey girilmedi', 'Yeni listede uymayan sat\u0131r \u00e7ok: {m} sat\u0131rdan {n}. Bakmak i\u00e7in t\u0131kla.'] };

function notice(event, lang) {
  if (!['run', 'table'].includes(event.event) || !event.ended || event.by !== 'schedule') return null;
  const bad = ['failed', 'unsure'].includes(event.status) || (event.missed || []).some(row => !row.empty);
  if (!event.repair && !bad && !event.fresh && !event.late) return null;
  const [stopped, button, answer, other, waits, unsure, still, long, none, odd] = WORDS[lang] || WORDS.en, only = !event.repair && !bad, strange = only && event.fresh && event.strange, title = !only ? stopped : strange ? none : event.fresh ? waits : still;
  const body = strange ? odd.replace('{n}', event.strange[0]).replace('{m}', event.strange[1]) : only ? (event.fresh ? unsure : long).replace('{n}', event.fresh || event.late) : !event.repair ? other : event.problem === 'answer' ? answer : button;
  return { title: title.replace('{title}', () => event.title), body, at: `#/flow/${encodeURIComponent(event.flow)}` };
}
module.exports = { notice };
