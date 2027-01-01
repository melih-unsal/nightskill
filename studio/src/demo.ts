import type { Agent, Bridge, Card, Event, Flow, Look, Repair, Run, Saved, Schedule } from './types';
import { Problem } from './types';
import { settings } from './settings';

// The app without a computer behind it: sample flows, and runs that only play. The bar at the top says so.
const tr = () => settings().lang === 'tr';
const wait = (ms: number) => new Promise(done => setTimeout(done, ms));
const item = (step: number, kind: string, more: object = {}) => ({ step, kind, label: '', ...more });
const card = (id: string, kind: string, items: any[], sends = false): Card => ({ id, kind, loop: '', items, sends, steps: ['read', 'check'].includes(kind) ? [] : items.map(i => i.step) });
const input = (name: string, label: string, example: string) => ({ name, label, description: label, example, list: false });

export const sampleFlow = () => customer();
function customer(): Flow {
  const l = tr() ? ['Ad soyad', 'E-posta', 'Şirket', 'Durum', 'Yeni müşteri', 'Kaydet', 'Müşteri ekle'] : ['Name', 'Email', 'Company', 'Status', 'New customer', 'Save', 'Add a customer'];
  return {
    name: 'add-a-customer', title: l[6], description: l[6], site: 'crm.example.com', hosts: ['crm.example.com'], by: 'you', acts: true, shared: '', login: true, seconds: 74, changed: 3,
    inputs: [input('name', l[0], 'Ada Park'), input('email', l[1], 'ada@example.com'), input('company', l[2], 'Park Studio')],
    cards: [card('c0', 'open', [item(0, 'open', { host: 'crm.example.com', path: '/customers', value: 'https://crm.example.com/customers' })]),
      card('c1', 'login', [item(1, 'type', { label: l[1], value: '<<login.user>>', input: 'login.user' }), item(2, 'type', { label: '', value: '<<login.password>>', input: 'login.password' })]),
      card('c2', 'click', [item(3, 'click', { role: 'button', label: l[4] })]),
      card('c3', 'fill', [item(4, 'type', { label: l[0], value: '<<name>>', input: 'name' }), item(5, 'type', { label: l[1], value: '<<email>>', input: 'email' }),
        item(6, 'type', { label: l[2], value: '<<company>>', input: 'company' }), item(7, 'choose', { label: l[3], value: 'Lead', input: '' })]),
      card('c4', 'click', [item(8, 'click', { role: 'button', label: l[5], sends: true })], true),
      card('c5', 'check', [item(8, 'read', { read: 0, names: [], value: tr() ? '<<name>> eklendi' : '<<name>> was added' })])],
  };
}
function rate(): Flow {
  return {
    name: 'euro-rate', title: tr() ? 'Günün euro kuru' : 'Today\'s euro rate', description: '', site: 'rates.example.com', hosts: ['rates.example.com'], by: 'Claude Code', acts: false, shared: '', login: false, seconds: 31, changed: 2, inputs: [],
    cards: [card('c0', 'open', [item(0, 'open', { host: 'rates.example.com', path: '/daily', value: 'https://rates.example.com/daily' })]), card('c1', 'read', [item(0, 'read', { read: 0, names: ['rate'], value: 'Euro [rate]' })])],
  };
}
// The site of this one gave its button another name, so that its first run stops there and is repaired.
const leaveWords = () => tr() ? ['Başlangıç', 'Bitiş', 'Tür', 'İzin iste', 'Gönder', 'Yıllık', 'Talebi gönder', 'İptal'] : ['First day', 'Last day', 'Kind', 'Request leave', 'Send', 'Annual', 'Send request', 'Cancel'];
const sampleLook = (given: Record<string, string>): Look => {
  const l = leaveWords(), text = (x: number, y: number, s: string, more = '') => `<text x="${x}" y="${y}" font-family="sans-serif" font-size="17" ${more}>${s}</text>`, safe = (s = '') => s.replace(/[<&]/g, '');
  const field = (y: number, name: string, value: string) => text(60, y, name, 'font-weight="600"') + `<rect x="60" y="${y + 9}" width="420" height="40" rx="8" fill="#fff" stroke="#cfcde0"/>` + text(74, y + 35, value);
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="800" height="440"><rect width="800" height="440" fill="#f4f3f9"/>${text(60, 52, l[3], 'style="font-size:26px;font-weight:700"')}${field(92, l[0], safe(given.from))}${field(172, l[1], safe(given.to))}${field(252, l[2], l[5])}` +
    `<rect x="60" y="330" width="190" height="46" rx="10" fill="#3b37c4"/>${text(155, 359, l[6], 'fill="#fff" text-anchor="middle" font-weight="600"')}<rect x="264" y="330" width="110" height="46" rx="10" fill="#dedce8"/>${text(319, 359, l[7], 'text-anchor="middle" font-weight="600"')}</svg>`;
  return { ...sampleRepair(), host: 'hr.example.com', width: 800, height: 440, picture: `data:image/svg+xml,${encodeURIComponent(svg)}`, given, controls: [{ name: l[6], css: '', x: 60, y: 330, w: 190, h: 46 }, { name: l[7], css: '', x: 264, y: 330, w: 110, h: 46 }] };
};
const sampleRepair = (): Repair => { const l = leaveWords(); return { id: 'sample', step: 5, label: l[4], kind: 'click', front: false, guess: l[6], pick: 0, names: [{ pick: 0, name: l[6] }, { pick: 1, name: l[7] }] }; };
function leave(called = ''): Flow {
  const l = leaveWords();
  return {
    name: 'request-leave', title: tr() ? 'İzin formu' : 'Leave request', description: '', site: 'hr.example.com', hosts: ['hr.example.com'], by: 'nightskill', acts: true, shared: '', login: false, seconds: 52, changed: 1,
    inputs: [input('from', l[0], '2027-01-04'), input('to', l[1], '2027-01-08')],
    cards: [card('c0', 'open', [item(0, 'open', { host: 'hr.example.com', path: '/leave', value: 'https://hr.example.com/leave' })]), card('c1', 'click', [item(1, 'click', { role: 'link', label: l[3] })]),
      card('c2', 'fill', [item(2, 'type', { label: l[0], value: '<<from>>', input: 'from' }), item(3, 'type', { label: l[1], value: '<<to>>', input: 'to' }), item(4, 'choose', { label: l[2], value: l[5], input: '' })]),
      card('c3', 'click', [item(5, 'click', { role: 'button', label: called || l[4], sends: true })], true), card('c4', 'check', [item(5, 'read', { read: 0, names: [], value: tr() ? 'talebin alındı' : 'request received' })])],
  };
}

const sampleSaved = (): Saved => {
  const l = tr() ? ['Girişteki hatayı düzelt', 'Dışa aktarmaya tarih filtresi ekle', 'Yavaş sorguyu hızlandır', 'Ödeme testlerini güncelle'] : ['Fix the error at sign-in', 'Add a date filter to the export', 'Make the slow query fast', 'Update the payment tests'];
  const sessions = [...Array(11)].map((_, k) => ({ id: String(k), at: Date.now() / 1000 - k * 86_400 * 0.9 - 3600, project: k % 3 ? 'shop' : 'api', asked: l[k % 4], requests: 9 + k * 7 % 13, tokens: 210_000 + k * 97_000 % 410_000, not_sent: (9 + k * 7 % 13) * 10_900, usd: 0.05 }));
  const sum = (k: 'tokens' | 'not_sent' | 'usd') => sessions.reduce((a, s) => a + s[k], 0);
  return { on: true, there: true, agents: [{ id: 'claude', name: 'Claude Code', on: true, heard: true }, { id: 'codex', name: 'Codex', on: true, heard: true }], before: 23_600, after: 12_700, away: { tools: ['Agent', 'Workflow', 'Monitor', 'NotebookEdit'], skills: ['loop', 'schedule'] }, waiting: 0, not_sent: sum('not_sent'), usd_not_sent: sum('not_sent') * 0.1 / 1e6, tokens: sum('tokens'), usd: sum('usd'), learning_usd: 0.004, ahead: { on: true, times: 9, usd: 0.063, seconds: 13 }, right: { of: 8, times: 7 }, sessions,
    projects: [{ path: '/shop', name: 'shop', sessions: 7, remembers: 412, notes: tr() ? ['Testler: `npm test -- --run`. Tarayıcı testleri burada çalışmaz.', 'Fiyat değişince src/price.ts ile docs/prices.md birlikte değişir.'] : ['Tests: `npm test -- --run`. The browser tests do not work here.', 'When a price changes, src/price.ts and docs/prices.md change together.'] }] };
};

export function demoBridge(speed = 1): Bridge {
  const listeners = new Set<(e: Event) => void>();
  const tell = (e: Event) => listeners.forEach(l => l(e));
  const extra = new Map<string, Flow>(), gone = new Set<string>(), titles = new Map<string, string>();
  const copilot = sampleSaved();
  let auto = false, broken: Record<string, string> | null = null, called = '';
  const flows = () => [customer(), rate(), { ...leave(called), repair: broken ? sampleRepair() : null }, ...extra.values()].filter(f => !gone.has(f.name)).map(f => ({ ...f, title: titles.get(f.name) || f.title, last: runs.find(r => r.flow === f.name) || null }));
  const day = 86_400_000, at = (ago: number) => new Date(Date.now() - ago).toISOString();
  const runs: Run[] = [
    { id: 'r3', flow: 'euro-rate', title: rate().title, at: at(day * .2), by: 'schedule', status: 'done', answer: '1.17', seconds: 1.8 },
    { id: 'r2', flow: 'add-a-customer', title: customer().title, at: at(day * 1.1), by: 'you', status: 'done', rows: { done: 48 }, table: 'leads.csv', result: 'leads - done.csv', seconds: 151 },
    { id: 'r1', flow: 'euro-rate', title: rate().title, at: at(day * 1.2), by: 'schedule', status: 'done', answer: '1.16', seconds: 1.7 },
  ];
  let schedules: Schedule[] = [{ id: 's1', flow: 'euro-rate', at: '08:31', days: [0, 1, 2, 3, 4], on: true, given: {}, table: '', next: new Date(Date.now() + day * .6).toISOString() }];
  const agents: Agent[] = [['claude-desktop', 'Claude', true, false], ['claude', 'Claude Code', true, true], ['cursor', 'Cursor', true, false], ['codex', 'Codex', false, false], ['openclaw', 'OpenClaw', false, false], ['gemini', 'Gemini CLI', false, false],
    ['copilot', 'GitHub Copilot CLI', false, false], ['vscode', 'VS Code', false, false], ['windsurf', 'Windsurf', false, false]].map(([id, label, there, connected]) => ({ id, label, there, connected, seen: 0, restart: id === 'claude-desktop' }) as Agent);
  const stopped = new Set<string>(), trusts = new Set<string>();
  const find = (name: unknown) => { const f = flows().find(x => x.name === name); if (!f) throw new Problem('gone'); return { ...f, reopens: !trusts.has(f.name) }; };
  let recording: ReturnType<typeof setTimeout>[] = [];

  const commands: Record<string, (q: any) => any> = {
    hello: () => ({ version: 'demo', platform: 'demo' }),
    flows, flow: q => find(q.flow),
    change: q => { for (const c of q.changes) { if (c.do === 'title') titles.set(q.flow, c.title); if (c.do === 'reopen') trusts[c.on ? 'delete' : 'add'](q.flow); } return find(q.flow); },
    copy: q => { const f = find(q.flow); const made = { ...f, name: `${f.name}-${extra.size + 2}`, title: `${f.title} 2` }; extra.set(made.name, made); return made; },
    remove: q => { gone.add(q.flow); extra.delete(q.flow); return true; },
    history: q => runs.filter(r => !q.flow || r.flow === q.flow),
    'history.clear': () => { runs.length = 0; return true; },
    schedule: () => schedules,
    'schedule.put': q => (schedules = [...schedules.filter(s => s.id !== q.schedule), { given: {}, table: '', ...q, id: q.schedule || `s${Date.now()}`, on: q.on !== false, next: new Date(Date.now() + day / 2).toISOString() }]),
    'schedule.remove': q => (schedules = schedules.filter(s => s.id !== q.schedule)),
    logins: () => [{ site: 'crm.example.com', how: 'password', user: 'melis@example.com', at: 0 }],
    agents: () => agents,
    copilot: q => { if (q.what === 'on' || q.what === 'off') copilot.on = q.what === 'on'; if (q.what === 'ahead' || q.what === 'no-ahead') copilot.ahead = { ...copilot.ahead!, on: q.what === 'ahead' }; if (q.what === 'forget') copilot.projects[0].notes = copilot.projects[0].notes.filter(x => x !== q.note); return { ...copilot }; },
    'agent.connect': async q => { await wait(500 * speed); const a = agents.find(x => x.id === q.agent)!; a.connected = a.there = true; return a; },
    'agent.disconnect': q => { const a = agents.find(x => x.id === q.agent)!; a.connected = false; return a; },
    'agent.text': () => JSON.stringify({ mcpServers: { nightskill: { command: 'nightskill', args: ['mcp'] } } }, null, 2),
    share: () => ({ link: 'https://example.com/open#demo', code: 'demo', notes: [] }),
    'run.stop': q => stopped.add(q.run),
    settings: q => { if (q.change) auto = !!q.change.auto_repair; return { auto_repair: auto }; },
    'repair.look': () => sampleLook(broken || {}),
    'repair.put': q => { called = sampleRepair().names[q.pick].name; broken = null; return find(q.flow); },
    'repair.undo': () => { called = ''; return true; },
    async run(q) {
      const f = find(q.flow), began = Date.now(), stops = f.name === 'request-leave' && !called;
      tell({ event: 'run', run: q.run, flow: f.name, card: '', status: 'started' });
      for (const c of f.cards) {
        tell({ event: 'run', run: q.run, flow: f.name, card: c.id, status: 'running' });
        await wait((c.kind === 'open' ? 700 : 450) * speed);
        if (stopped.has(q.run)) break;
        if (stops && c.sends) {
          if (auto) { called = leaveWords()[6]; continue; }
          broken = q.given || {};
          const run: Run = { id: q.run, flow: f.name, title: f.title, at: new Date().toISOString(), by: q.by || 'you', status: 'failed', problem: 'missing', card: c.id, seconds: (Date.now() - began) / 1000 };
          runs.unshift(run);
          tell({ ...run, event: 'run', run: q.run, ended: true });
          return run;
        }
      }
      const run: Run = { id: q.run, flow: f.name, title: f.title, at: new Date().toISOString(), by: q.by || 'you', status: stopped.has(q.run) ? 'stopped' : 'done', answer: f.name === 'euro-rate' ? '1.17' : '', ...(f.acts && f.reopens && !stopped.has(q.run) ? { reopened: { same: f.inputs.map(i => i.label), wrong: [], unseen: [] } } : {}), ...(stops && called ? { repaired: [{ was: leaveWords()[4], now: called, front: false }] } : {}), seconds: (Date.now() - began) / 1000 };
      runs.unshift(run);
      tell({ ...run, event: 'run', run: q.run, ended: true });
      return run;
    },
    'table.look': q => ({ path: q.path, name: 'leads.csv', columns: ['Name', 'Email', 'Company'], count: 24, done: 0, match: Object.fromEntries(find(q.flow).inputs.slice(0, 3).map((i, n) => [i.name, ['Name', 'Email', 'Company'][n]])),
      rows: [['Bo Lee', 'bo@example.com', 'Lee Foods'], ['Cy Roe', 'cy@example.com', 'Roe Cars'], ['Di Fox', 'di@example.com', 'Fox Design']].map(r => ({ Name: r[0], Email: r[1], Company: r[2] })) }),
    async 'table.run'(q) {
      const f = find(q.flow), of = q.limit || 24, began = Date.now();
      tell({ event: 'table', run: q.run, flow: f.name, status: 'started', of, rows: 24 });
      let done = 0;
      for (; done < of && !stopped.has(q.run); done++) {
        await wait(220 * speed);
        tell({ event: 'table', run: q.run, flow: f.name, row: done + 1, at: done + 1, of, status: 'done' });
      }
      const run: Run = { id: q.run, flow: f.name, title: f.title, at: new Date().toISOString(), by: 'you', status: done < of ? 'stopped' : of < 24 ? 'partly' : 'done', rows: { done, ...(done < 24 ? { 'not run': 24 - done } : {}) }, ...(f.acts && f.reopens && done ? { reopened: { same: done, unseen: 0, wrong: 0, fields: {} } } : {}), result: 'leads - done.csv', table: 'leads.csv', seconds: (Date.now() - began) / 1000 };
      runs.unshift(run);
      tell({ ...run, event: 'table', run: q.run, ended: true });
      return run;
    },
    'record.start': q => {
      const l = tr() ? ['Yeni müşteri', 'Ad soyad', 'E-posta', 'Kaydet'] : ['New customer', 'Name', 'Email', 'Save'];
      const seen: [string, string][] = [['click', l[0]], ['type', l[1]], ['type', l[2]], ['click', l[3]]];
      recording = [...seen.map(([op, label], n) => setTimeout(() => tell({ event: 'record', status: 'event', op, label, count: n + 2 }), (900 + n * 1100) * speed)),
        setTimeout(() => tell({ event: 'record', status: 'done', signin: false }), 5600 * speed)];
      return { url: q.url };
    },
    'record.stop': q => {
      recording.forEach(clearTimeout);
      const made = { ...customer(), name: `taught-${extra.size + 1}`, title: q.title || customer().title, login: false, seconds: 6, changed: Date.now() };
      made.cards = made.cards.filter(c => c.kind !== 'login');
      extra.set(made.name, made);
      return { flow: made, login: '', notes: [], checked: true };
    },
    'record.cancel': () => { recording.forEach(clearTimeout); return true; },
    async say() {
      const l = tr() ? ['Yeni müşteri', 'Ad soyad', 'E-posta', 'Kaydet'] : ['New customer', 'Name', 'Email', 'Save'];
      for (const [op, label] of [['open', 'crm.example.com'], ['click', l[0]], ['type', l[1]], ['type', l[2]], ['click', l[3]]]) { await wait(800 * speed); tell({ event: 'live', agent: 'nightskill', op, label }); }
      const made = { ...customer(), name: `said-${extra.size + 1}`, by: 'nightskill', login: false, changed: Date.now() };
      extra.set(made.name, made);
      return { flow: made, text: '', usd: 0.0012 };
    },
    'say.stop': () => true, 'say.reply': () => true, 'login.remove': () => true, 'login.save': () => true,
    'import.look': () => { throw new Problem('demo'); },
  };
  return {
    surface: 'demo',
    async ask(command, more = {}) {
      const does = commands[command];
      if (!does) throw new Problem(`the demo has no ${command}`);
      await wait(20 * speed);
      return structuredClone(await does(more));
    },
    on(listen) { listeners.add(listen); return () => listeners.delete(listen); },
  };
}

export function desktopBridge(): Bridge {
  const app = window.nightskill!;
  return {
    surface: 'desktop',
    async ask(command, more = {}) {
      const said = await app.ask({ do: command, ...more });
      if (!said.ok) throw new Problem(said.error || '', said.problem);
      return said.data;
    },
    on: listen => app.on(listen),
  };
}
