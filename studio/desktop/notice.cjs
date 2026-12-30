// Said by the system when a flow that ran by itself did not work, and nobody looks at the app.
const WORDS = { en: ['{title} stopped', 'The site changed a button. Shall I repair the step?', 'The answer is somewhere else on the page. Show me where?', 'It did not work when it ran by itself. Click to see why.', '{title}: rows wait for you', 'Not sure what they belong to: {n}. Click to look at them.'], tr: ['{title} durdu', 'Site bir d\u00fc\u011fmeyi de\u011fi\u015ftirmi\u015f. Ad\u0131m\u0131 onaray\u0131m m\u0131?', 'Cevap sayfada ba\u015fka bir yerde. Yerini g\u00f6sterir misin?', 'Kendi kendine \u00e7al\u0131\u015f\u0131rken olmad\u0131. Nedenini g\u00f6rmek i\u00e7in t\u0131kla.', '{title}: seni bekleyen sat\u0131rlar var', 'Neye ait oldu\u011fundan emin olamad\u0131klar\u0131m: {n}. Bakmak i\u00e7in t\u0131kla.'] };

function notice(event, lang) {
  if (!['run', 'table'].includes(event.event) || !event.ended || event.by !== 'schedule') return null;
  const bad = ['failed', 'unsure'].includes(event.status) || (event.missed || []).some(row => !row.empty);
  if (!event.repair && !bad && !event.fresh) return null;
  const [stopped, button, answer, other, waits, unsure] = WORDS[lang] || WORDS.en, only = !event.repair && !bad, title = only ? waits : stopped, body = only ? unsure.replace('{n}', event.fresh) : !event.repair ? other : event.problem === 'answer' ? answer : button;
  return { title: title.replace('{title}', () => event.title), body, at: `#/flow/${encodeURIComponent(event.flow)}` };
}
module.exports = { notice };
