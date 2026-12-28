// What the events of the app (src/analytics.ts) say, for whoever runs the project:
//   node analytics/dashboard.mjs make   puts the dashboard into PostHog, or brings it up to date
//   node analytics/dashboard.mjs week   says how the last seven days went, next to the seven before
// It needs POSTHOG_PROJECT and a personal key with dashboard:write, insight:write and query:read in POSTHOG_KEY. A session that adds the key to
// its requests by itself needs no POSTHOG_KEY.
const HOST = 'https://eu.posthog.com';
export const NAME = 'nightskill';

const event = (name, { math = 'dau', ...where } = {}) => ({ kind: 'EventsNode', event: name, name, math,
  properties: Object.entries(where).map(([key, value]) => ({ key, value: Array.isArray(value) ? value : [value], operator: 'exact', type: 'event' })) });
// Only what a published app or the web app sent. Tests have no version.
const REAL = '^(web|[1-9])';
const view = source => ({ kind: 'InsightVizNode', source: { filterTestAccounts: false, properties: [{ key: 'version', value: REAL, operator: 'regex', type: 'event' }], ...source } });
const trend = (series, more = {}) => view({ kind: 'TrendsQuery', series, interval: 'week', dateRange: { date_from: '-90d' }, ...more });
const split = (series, by, days = '-30d') => view({ kind: 'TrendsQuery', series, interval: 'day', dateRange: { date_from: days }, breakdownFilter: { breakdown: by, breakdown_type: 'event' }, trendsFilter: { display: 'ActionsBarValue' } });
const funnel = (series, days = 14) => view({ kind: 'FunnelsQuery', series, dateRange: { date_from: '-30d' }, funnelsFilter: { funnelWindowInterval: days, funnelWindowIntervalUnit: 'day', funnelVizType: 'steps' } });
const entity = id => ({ id, name: id, type: 'events', kind: 'EventsNode' });

export const TILES = [
  ['From the first start to a job that ran', 'Where people are lost. The step with the largest drop is what to work on.', funnel([event('welcome_done'), event('teach_started'), event('flow_made'), event('run_ended', { result: 'done' })])],
  ['People who ran something, each week', 'The number that counts: somebody got work done with it.', trend([event('run_ended', { result: ['done', 'partly'] })])],
  ['Do they come back', 'Of those whose first job ran in a week, how many ran something in the weeks after.', view({ kind: 'RetentionQuery', dateRange: { date_from: '-8w' }, retentionFilter: { period: 'Week', totalIntervals: 8, retentionType: 'retention_first_time', targetEntity: entity('run_ended'), returningEntity: entity('run_ended') } })],
  ['Where new people heard of it', 'Their own answer at the first start.', split([event('welcome_done')], 'how_heard')],
  ['When people agreed to be counted', 'At the first start, after the first run that worked, or in the settings. Who says no is in no number here.', split([event('help_agreed')], 'when', '-90d')],
  ['From the web page to the download', '', funnel([event('app_opened', { surface: 'web' }), event('download_clicked')], 1)],
  ['Links sent from a phone to a computer', 'Most people come by phone, and the app needs a computer.', split([event('link_sent')], 'how')],
  ['How flows are taught', 'By showing, by an assistant, or by saying it.', split([event('flow_made')], 'way')],
  ['Teaching that ended with nothing', 'Learned, nothing, or cancelled, for each way.', split([event('teach_ended', { math: 'total' })], 'result')],
  ['Say it: from the key to a flow', 'Whether asking for an own key is too much.', funnel([event('key_seen'), event('key_checked', { result: 'works' }), event('teach_ended', { way: 'say', result: 'learned' })])],
  ['What is wrong with keys', '', split([event('key_checked', { math: 'total' })], 'result')],
  ['Assistants that were connected', '', split([event('agent_connected', { result: 'connected' })], 'agent')],
  ['How runs end', '', split([event('run_ended', { math: 'total' })], 'result')],
  ['Which step fails', 'The kind of card on which a run stopped.', split([event('run_ended', { math: 'total', result: ['failed', 'unsure'] })], 'step_kind')],
  ['Repairing a changed step', 'asked: a yes to the question. by_itself: without a question. taken_back: it was wrong.', split([event('step_repaired', { math: 'total' })], 'how')],
  ['Why it fails', '', split([event('run_ended', { math: 'total', result: ['failed', 'unsure'] })], 'problem')],
  ['What kind of sites', 'Only the kind. The site itself is never sent.', split([event('flow_made')], 'site_kind', '-90d')],
  ['How the first flow was', 'Easy, fine, hard; and what the job is about.', split([event('survey_answered', { math: 'total' })], 'answer', '-90d')],
];

export function client({ project = process.env.POSTHOG_PROJECT, key = process.env.POSTHOG_KEY, send = fetch } = {}) {
  if (!/^\d+$/.test(project || '')) throw new Error('POSTHOG_PROJECT is the number in the address of the project');
  return async (method, path, body) => {
    const said = await send(`${HOST}/api/projects/${project}${path}`, { method, headers: { 'content-type': 'application/json', ...(key ? { authorization: `Bearer ${key}` } : {}) }, body: body && JSON.stringify(body) });
    if (!said.ok) throw new Error(`PostHog said ${said.status} to ${method} ${path}: ${(await said.text()).slice(0, 300)}`);
    return said.json();
  };
}

/** Makes what is missing and changes what is there, so that it can be run again after TILES changed. */
export async function make(ask) {
  const boards = await ask('GET', '/dashboards/?limit=100');
  const board = boards.results.find(b => b.name === NAME && !b.deleted) || await ask('POST', '/dashboards/', { name: NAME, description: 'Made by studio/analytics/dashboard.mjs', pinned: true });
  const whole = await ask('GET', `/dashboards/${board.id}/`), there = new Map((whole.tiles || []).filter(t => t.insight).map(t => [t.insight.name, t.insight.id]));
  let made = 0;
  for (const [name, description, query] of TILES) {
    if (there.has(name)) await ask('PATCH', `/insights/${there.get(name)}/`, { description, query });
    else { await ask('POST', '/insights/', { name, description, query, dashboards: [board.id], saved: true }); made++; }
  }
  return { id: board.id, made, changed: TILES.length - made };
}

const COUNTS = `select if(timestamp >= now() - interval 7 day, 'now', 'before') as week,
  uniqIf(person_id, event = 'welcome_done') as fresh, uniqIf(person_id, event = 'app_opened' and properties.surface = 'desktop') as open,
  uniqIf(person_id, event = 'flow_made') as taught, uniqIf(person_id, event = 'run_ended' and properties.result in ('done', 'partly')) as ran,
  countIf(event = 'run_ended') as runs, countIf(event = 'run_ended' and properties.result in ('failed', 'unsure')) as bad, uniqIf(person_id, event = 'download_clicked') as downloads
  from events where match(properties.version, '${REAL}') and timestamp >= now() - interval 14 day group by week`;
const WORST = `select properties.step_kind as step, properties.problem as problem, count() as times from events
  where match(properties.version, '${REAL}') and event = 'run_ended' and properties.result in ('failed', 'unsure') and timestamp >= now() - interval 7 day group by step, problem order by times desc limit 3`;
const HEARD = `select properties.how_heard as source, uniq(person_id) as people from events where match(properties.version, '${REAL}') and event = 'welcome_done' and timestamp >= now() - interval 7 day group by source order by people desc limit 5`;

export async function week(ask) {
  const rows = async query => { const said = await ask('POST', '/query/', { query: { kind: 'HogQLQuery', query } }); return said.results.map(r => Object.fromEntries(r.map((v, n) => [said.columns[n], v]))); };
  const [counts, worst, heard] = [await rows(COUNTS), await rows(WORST), await rows(HEARD)];
  const none = { fresh: 0, open: 0, taught: 0, ran: 0, runs: 0, bad: 0, downloads: 0 }, now = { ...none, ...counts.find(r => r.week === 'now') }, before = { ...none, ...counts.find(r => r.week === 'before') };
  const line = (label, key) => `${label.padEnd(34)}${String(now[key]).padStart(7)}   (${before[key]} the week before)`;
  const part = (a, b) => b ? `${Math.round(a / b * 100)}%` : 'nobody yet';
  return [line('Clicked a download', 'downloads'), line('Started it for the first time', 'fresh'), line('Had it open', 'open'), line('Taught a flow', 'taught'), line('Ran something that worked', 'ran'), line('Runs', 'runs'),
    `Runs that failed: ${part(now.bad, now.runs)} (${part(before.bad, before.runs)} the week before)`,
    ...(worst.length ? ['Fails most at:', ...worst.map(w => `  ${w.step || 'before the first step'}: ${w.problem || 'unknown'}, ${w.times} times`)] : []),
    ...(heard.length ? ['New people heard of it from:', ...heard.map(h => `  ${h.source || 'no answer'}: ${h.people}`)] : [])].join('\n');
}

if (process.argv[1] && import.meta.url === new URL(`file://${process.argv[1]}`).href) {
  const what = { make, week }[process.argv[2]];
  if (!what) { console.error('say make or week'); process.exit(2); }
  const said = await what(client());
  console.log(typeof said === 'string' ? said : `${HOST}/project/${process.env.POSTHOG_PROJECT}/dashboard/${said.id}: ${said.made} new, ${said.changed} up to date`);
}
