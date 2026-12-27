// Said by the system when a flow that ran by itself stopped at a step that can be repaired, and nobody looks at the app.
const WORDS = { en: ['{title} stopped', 'The site changed a button. Shall I repair the step?'], tr: ['{title} durdu', 'Site bir d\u00fc\u011fmeyi de\u011fi\u015ftirmi\u015f. Ad\u0131m\u0131 onaray\u0131m m\u0131?'] };

function notice(event, lang) {
  if (!['run', 'table'].includes(event.event) || !event.ended || !event.repair || event.by !== 'schedule') return null;
  const [title, body] = WORDS[lang] || WORDS.en;
  return { title: title.replace('{title}', () => event.title), body, at: `#/flow/${encodeURIComponent(event.flow)}` };
}
module.exports = { notice };
