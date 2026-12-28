import { settings, change } from './settings';
import type { Surface } from './types';

// What is counted, and nothing else: an event or a property that is not in this list is not sent. No key, password, typed text, table, page,
// picture or name of a site is ever a property. Nothing is sent before the person said yes.
export const EVENTS: Record<string, string[]> = {
  app_opened: ['first', 'how_heard'],
  welcome_done: ['how_heard'],
  teach_started: ['way'],
  teach_ended: ['way', 'result', 'steps', 'site_kind', 'checked'],
  flow_made: ['way', 'agent', 'steps', 'site_kind', 'first'],
  run_ended: ['how', 'by', 'result', 'problem', 'step_kind', 'rows', 'seconds', 'first', 'site_kind'],
  step_repaired: ['how', 'step_kind', 'choice'],
  key_seen: [],
  key_checked: ['provider', 'result'],
  agent_connected: ['agent', 'result'],
  schedule_set: ['days'],
  flow_shared: [],
  flow_taken: ['from'],
  signed_in: [],
  download_clicked: ['system'],
  link_sent: ['how'],
  app_updated: ['result'],
  survey_answered: ['question', 'answer'],
  help_agreed: ['when'],
};
const HOST = 'https://eu.i.posthog.com/capture/';
const TOKEN: string = import.meta.env.VITE_POSTHOG_TOKEN || '';
let about = { surface: 'demo' as Surface, version: '', system: '' };
export const setAbout = (more: Partial<typeof about>) => { about = { ...about, ...more }; };

const SAFE = /^[\w .+-]{0,40}$/;
export function clean(event: string, properties: Record<string, unknown>): Record<string, unknown> | null {
  const allowed = EVENTS[event];
  if (!allowed) return null;
  const out: Record<string, unknown> = {};
  for (const key of allowed) {
    const value = properties[key];
    if (typeof value === 'boolean' || typeof value === 'number' || (typeof value === 'string' && SAFE.test(value))) out[key] = value;
  }
  return out;
}

export function count(event: string, properties: Record<string, unknown> = {}, send: typeof fetch = fetch, token = TOKEN) {
  const kept = clean(event, properties);
  if (!kept || !token || settings().share !== true || about.surface === 'demo') return false;
  if (!settings().id) change({ id: crypto.randomUUID() });
  const body = JSON.stringify({ api_key: token, event, distinct_id: settings().id, timestamp: new Date().toISOString(),
    properties: { ...kept, ...about, lang: settings().lang, $ip: null, $geoip_disable: true, $process_person_profile: true, $set: { surface: about.surface, how_heard: settings().source } } });
  send(HOST, { method: 'POST', headers: { 'content-type': 'application/json' }, body, keepalive: true }).catch(() => { /* counting never gets in the way */ });
  return true;
}

/** Numbers as sizes: how many exactly is nobody's business. */
export function size(n: number): string {
  for (const top of [0, 1, 5, 10, 25, 50, 100, 500, 1000]) if (n <= top) return `up to ${top}`;
  return 'more';
}

// A site as a kind of site. Its name never leaves the computer: what is not known here is "other".
const KINDS: [string, RegExp][] = [
  ['crm', /salesforce|hubspot|pipedrive|zoho|crm|freshsales|bitrix/], ['shop', /shopify|amazon|etsy|ebay|trendyol|hepsiburada|n11|woocommerce|shop|store|magento/],
  ['mail', /mail\.|gmail|outlook|yahoo/], ['social', /facebook|instagram|linkedin|twitter|^x\.com|reddit|tiktok|youtube/], ['office', /docs\.google|notion|airtable|trello|asana|monday\.com|jira|atlassian|sharepoint|office/],
  ['money', /bank|paypal|stripe|quickbooks|xero|parasut|invoice|fatura/], ['public', /\.gov|\.gob|europa\.eu|\.edu/], ['support', /zendesk|freshdesk|intercom|helpdesk/], ['practice', /nightskill|practice/], ['own network', /^localhost|^127\.|^10\.|^192\.168\.|\.local$/],
];
export const siteKind = (host: string) => KINDS.find(([, fits]) => fits.test(host.toLowerCase()))?.[0] || 'other';
