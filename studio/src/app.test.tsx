import { readFileSync, readdirSync } from 'node:fs';
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest';
import { ALL, texts } from './text';
import { place } from './Canvas';
import { clean, count, setAbout, siteKind, EVENTS } from './analytics';
import { change, settings } from './settings';
import { cardTitle, named, pieces } from './words';
import { demoBridge } from './demo';
import { StoreProvider } from './store';
import { App } from './App';
import { linkCode } from './pages/Open';
import { barePlan, bareRun } from './cloud';
import { Ended } from './pages/Flow';
import { saved } from './pages/Home';
import { Copilot, CopilotOnWeb, MEASURED } from './pages/Copilot';
import { Match } from './pages/Match';
import { Get, onPhone } from './pages/Web';
import type { Flow } from './types';
import { Problem } from './types';

const files = readdirSync(__dirname, { recursive: true, encoding: 'utf8' }).filter(f => /\.tsx?$/.test(f) && !f.includes('.test.'));
const source = files.map(f => readFileSync(`${__dirname}/${f}`, 'utf8')).join('\n');

const pay = (row: number, payer: string, amount: number, why: string, pays: string[], others: string[][] = [pays]) => ({ row, payer, amount, why, pays, others, text: 'thanks', date: '2026-12-21' });
const list = (used: Record<string, string>) => ({ path: '/x/a.csv', name: 'a.csv', columns: Object.values(used), used });
const seen = { kind: 'payments', can: true, bank: list({ amount: 'Amount' }), invoices: list({ number: 'No', amount: 'Due' }), missing: [], none: 0, before: 2, taken: 0,
  sure: [pay(1, 'Ada Park', 240, 'number', ['INV-1']), pay(2, 'Bo Lee', 120, 'amount', ['INV-2'])], ask: [pay(3, 'M. Holm', 890, 'nobody', ['INV-3'], [['INV-3']]), pay(4, 'City Water', 31, 'nobody', [], [])],
  open: [['INV-1', 'Ada Park', 240], ['INV-2', 'Bo Lee', 120], ['INV-3', 'Holm Dental', 890]].map(([number, customer, due]) => ({ number, customer, due })) };

describe('the copilot of Claude Code', () => {
  afterEach(cleanup);
  it('shows what was not sent, and takes out a note that is wrong', async () => {
    change({ lang: 'en' });
    render(<StoreProvider bridge={demoBridge(0)}><Copilot /></StoreProvider>);
    await screen.findByText(/tokens were not sent, \d+% of what 11 sessions/);
    fireEvent.click(screen.getAllByRole('button', { name: 'Wrong, remove it' })[0]);
    await waitFor(() => expect(screen.queryByText(/npm test -- --run/)).toBeNull());
    screen.getByText(/change together/);
    screen.getByText(/remembers 412 earlier changes/);
    screen.getByText(/In 7 of 8 a file that it named was changed/);
    fireEvent.click(screen.getByRole('switch', { name: /Work beside/ }));
    await waitFor(() => expect(screen.queryByText(/tokens were not sent/)).toBeNull());
    expect(screen.queryByText('Haiku looks first')).toBeNull();
  });
  it('moves the switch at once, and back when it did not work', async () => {
    change({ lang: 'en' });
    const demo = demoBridge(0);
    let fail = (_: Error) => {};
    const bridge = { ...demo, ask: ((what: string, more?: Record<string, unknown>) => more?.what ? new Promise((_, no) => { fail = no; }) : demo.ask(what, more)) as typeof demo.ask };
    render(<StoreProvider bridge={bridge}><Copilot /></StoreProvider>);
    const it = () => screen.getByRole('switch', { name: /Work beside/ }) as HTMLInputElement;
    await screen.findByText(/tokens were not sent/);
    const was = it().checked;
    fireEvent.click(it());
    await waitFor(() => expect(it().checked).toBe(!was));
    fail(new Error('the settings are locked'));
    await waitFor(() => expect(it().checked).toBe(was));
  });
});

describe('what the copilot saved in the measurement', () => {
  afterEach(cleanup);
  it('is the number in the runs, on the web too', () => {
    const { plain, nightskill } = JSON.parse(readFileSync(`${__dirname}/../../reports/runs/copilot.json`, 'utf8')).summary;
    for (const [side, run] of [[MEASURED.alone, plain], [MEASURED.with, nightskill]]) { expect(run.right).toBe(`${side.solved} of ${MEASURED.runs}`); expect(side.usd).toBeCloseTo(run['mean cost'], 3); }
    const runs = (f: string) => JSON.parse(readFileSync(`${__dirname}/../../reports/runs/copilot-${f}.json`, 'utf8')).summary.nightskill['cost against plain'];
    for (const [f, part] of Object.entries(MEASURED.less)) { expect(Math.round(-100 * runs(f).change)).toBe(part); const [less, all] = runs(f)['tasks cheaper'].split(' of '); expect(less).toBe(all); }
    change({ lang: 'en' });
    render(<CopilotOnWeb />);
    screen.getByText('A bug fix for 41% less');
    screen.getByText('39 of 48 solved');
  });
});

describe('two lists', () => {
  afterEach(() => { cleanup(); delete (window as any).nightskill; });
  it('enters what is sure and what the person chose, and nothing else', async () => {
    change({ lang: 'en' });
    const files = ['/x/bank.csv', '/x/open.csv'], asked: [string, any][] = [], done = vi.fn();
    (window as any).nightskill = { pickTable: async () => files.shift(), settings: async () => ({}), update: async () => ({ state: 'off', version: '' }) };
    const bridge = { ...demoBridge(0), surface: 'desktop' as const, ask: async (what: string, q: any) => { asked.push([what, q]); return what === 'match.look' ? seen : what === 'match.make' ? { path: '/x/m.csv', rows: 2 } : []; } };
    render(<StoreProvider bridge={bridge as any}><Match flow="pay" done={done} back={() => {}} /></StoreProvider>);
    fireEvent.click(screen.getByText('What you want to enter')); await screen.findByText('bank.csv');
    expect(asked.some(([what]) => what === 'match.look')).toBe(false);
    fireEvent.click(screen.getByText('Where it belongs'));
    await screen.findByRole('button', { name: 'Make the table: 2' });
    fireEvent.click(screen.getAllByRole('checkbox', { hidden: true })[1]);
    fireEvent.click(screen.getByRole('button', { name: /INV-3.*Holm Dental/ }));
    fireEvent.click(await screen.findByRole('button', { name: 'Make the table: 2' }));
    await waitFor(() => expect(done).toHaveBeenCalledWith('/x/m.csv'));
    expect(asked.find(([what]) => what === 'match.make')![1]).toMatchObject({ first: '/x/bank.csv', second: '/x/open.csv', flow: 'pay', kind: 'payments', chosen: { 3: ['INV-3'] }, without: [2] });
  });

  it('shows what is the same, what is not, and lets the person choose the columns', async () => {
    change({ lang: 'en' });
    const files = ['/x/new.csv', '/x/mine.csv'], asked: [string, any][] = [], done = vi.fn(), row = (n: number, says: string[], why: string, pays: string[], others: string[][] = [pays]) => ({ row: n, says, why, pays, others, same: ['Reference'], differs: ['Recipient'], news: [['30', 30]] });
    const two = (more: object) => ({ kind: 'lists', can: false, missing: [], before: 3, first: { path: '/x/new.csv', name: 'new.csv', columns: ['Reference', 'Recipient'] }, second: { path: '/x/mine.csv', name: 'mine.csv', columns: ['Order', 'Customer'] }, strange: [5, 9],
      pairs: [['Reference', 'Order']], sure: [row(1, ['Ada Park', '1001'], 'same', ['0']), { ...row(4, ['A. Park', '7'], 'before', ['0']), learned: { name: 'a park', of: 'new/who', to: 'Ada Park', list: 'old.csv', row: 'A. Park, 6', at: '2026-01-02T08:30' } }], ask: [row(3, ['Di Fox', '1009'], 'nobody', [], []), row(2, ['Bo Lee', '1003'], 'differs', [], [['2'], ['1']])], open: [['1001', 'Ada Park'], ['1002', 'Bo Lee'], ['1003', 'Cem Kaya']].map((says, n) => ({ number: String(n), says, was: [[`${n * 20}.00`, n * 20]] })), changes: ['Price'], ...more });
    (window as any).nightskill = { pickTable: async () => files.shift(), settings: async () => ({}), update: async () => ({ state: 'off', version: '' }) };
    const bridge = { ...demoBridge(0), surface: 'desktop' as const, ask: async (what: string, q: any) => { asked.push([what, q]); return what === 'match.make' ? { path: '/x/m.csv', rows: 2 } : what !== 'match.look' ? [] : q.used ? two({}) : two({ missing: ['pairs'], pairs: [], sure: [], ask: [], open: [] }); } };
    render(<StoreProvider bridge={bridge as any}><Match flow="track" done={done} back={() => {}} /></StoreProvider>);
    fireEvent.click(screen.getByText('What you want to enter')); await screen.findByText('new.csv'); fireEvent.click(screen.getByText('Where it belongs'));
    fireEvent.change(await screen.findByRole('combobox', { name: 'What you want to enter' }), { target: { value: 'Reference' } });
    fireEvent.change(screen.getByRole('combobox', { name: 'Where it belongs' }), { target: { value: 'Order' } });
    await screen.findByText('The first one fits best, but this is different: Recipient');
    expect(asked.filter(([what]) => what === 'match.look').at(-1)![1]).toMatchObject({ used: { pairs: [['Reference', 'Order']] }, kind: 'lists', flow: 'track' });
    expect(screen.getAllByRole('heading', { level: 4 }).map(h => h.textContent)).toEqual(['Which one is it? 1', 'Not in the second list: 1']);
    expect(screen.getByRole('alert').textContent).toMatch(/^Look at the list first: 5 of 9 rows do not fit/);
    screen.getByText('The same in both: Reference'); screen.getByText('Rows that this flow entered before and that are left out: 3');
    screen.getByText(/^Your choice of Jan 2.*, in old.csv: A. Park, 6 is Ada Park\.$/);
    const looks = asked.filter(([what]) => what === 'match.look').length;
    fireEvent.click(screen.getByRole('button', { name: 'Forget this name', hidden: true }));
    await waitFor(() => expect(asked.filter(([what]) => what === 'match.look').length).toBe(looks + 1));
    expect(asked.find(([what]) => what === 'match.forget')![1]).toEqual({ first: '/x/new.csv', name: 'a park', of: 'new/who' });
    fireEvent.click(screen.getAllByRole('checkbox', { hidden: true }).at(-1)!);
    fireEvent.click(screen.getByRole('button', { name: /^1002, Bo Lee ?Price: 20.00 becomes 30 .\+50%.$/ }));
    fireEvent.click(await screen.findByRole('button', { name: 'Make the table: 2' }));
    await waitFor(() => expect(done).toHaveBeenCalledWith('/x/m.csv'));
    expect(asked.find(([what]) => what === 'match.make')![1]).toMatchObject({ first: '/x/new.csv', second: '/x/mine.csv', chosen: { 2: ['1'] }, used: { pairs: [['Reference', 'Order']] }, again: false });
  });
});

describe('words', () => {
  it('has every text that the app asks for, in both languages', () => {
    const asked = [...source.matchAll(/\bt\('([a-z][\w.]*)'/g)].map(m => m[1]);
    expect(asked.length).toBeGreaterThan(100);
    expect(asked.filter(k => !(k in ALL))).toEqual([]);
    for (const [key, both] of Object.entries(ALL)) {
      expect(both.length, key).toBe(2);
      const holes = (s: string) => [...s.matchAll(/\{\w+\}/g)].map(m => m[0]).sort().join();
      expect(holes(both[0]), key).toBe(holes(both[1]));
      expect(both.join(''), key).not.toMatch(/[\u2013\u2014]/);
    }
  });
  it('has a sentence for each problem of the engine', () => {
    for (const kind of ['browser', 'offline', 'login', 'nologin', 'wronglogin', 'password', 'refused', 'another', 'differs', 'answer', 'values', 'missing', 'other']) expect(ALL).toHaveProperty([`problem.${kind}`]);
    for (const kind of ['wrong_key', 'no_credit', 'too_fast', 'no_model', 'offline', 'not_a_key', 'provider']) expect(ALL).toHaveProperty([`key.${kind}`]);
    for (const status of ['done', 'failed', 'unsure', 'stopped', 'partly', 'running']) expect(ALL).toHaveProperty([`run.${status}`]);
  });
  it('names a card and shows its inputs', async () => {
    const flow = await demoBridge(0).ask('flow', { flow: 'add-a-customer' });
    expect(flow.cards.map((c: any) => cardTitle(c, texts('en'), flow))).toEqual(['Open crm.example.com', 'Sign in', 'Click "New customer"', 'Fill in the form', 'Click "Save"', 'Make sure it worked']);
    const click = (label: string): any => ({ id: 'c', kind: 'click', steps: [0], items: [{ step: 0, kind: 'click', label }] });
    expect(cardTitle(click('<<name>>'), texts('en'), flow)).toBe('Click the one named');
    expect([named(click('<<name>>'), flow), named(click('Delete <<name>>'), flow), named(click('Save'), flow)]).toEqual(['Name', '', '']);
    expect(cardTitle(click('Delete <<name>>'), texts('en'), flow)).toBe('Click "Delete Name"');
    expect(pieces('<<name>> was added', flow)).toEqual([{ text: 'Name', input: true }, { text: ' was added', input: false }]);
  });
});

describe('the canvas', () => {
  it('goes to the right in a wide box and down in a narrow one', () => {
    const wide = place([60, 80, 80, 160, 80, 60], 1500, 500), narrow = place([60, 80, 80, 160, 80, 60], 330, 500);
    expect(wide.across).toBeGreaterThan(2);
    expect(wide.spots[1].x).toBeGreaterThan(0);
    expect(narrow.across).toBe(1);
    expect(new Set(narrow.spots.map(s => s.x)).size).toBe(1);
    for (const { spots } of [wide, narrow]) for (let n = 1; n < spots.length; n++) expect(spots[n].y > spots[n - 1].y || spots[n].x > spots[n - 1].x).toBe(true);
  });
  it('has a place for each card in a box of any size', () => {
    for (const w of [-48, 0, 40, 300, 700]) for (const h of [-48, 0, 12, 300]) expect(place([60, 80, 80, 160, 80, 60], w, h).spots.length).toBe(6);
  });
});

describe('counting', () => {
  const send = vi.fn(async (..._: any[]) => new Response());
  beforeEach(() => { send.mockClear(); setAbout({ surface: 'desktop' }); });
  it('has no token in a test, so that no test counts as a person', () => { change({ share: true }); expect(count('app_opened', {}, send as any)).toBe(false); });
  it('sends nothing before a yes, and nothing without a token', () => {
    for (const share of [null, false]) { change({ share }); expect(count('app_opened', {}, send as any, 'token')).toBe(false); }
    change({ share: true });
    expect(count('app_opened', {}, send as any, '')).toBe(false);
    expect(send).not.toHaveBeenCalled();
    expect(count('app_opened', { first: true }, send as any, 'token')).toBe(true);
    expect(JSON.parse(send.mock.calls[0][1].body).distinct_id).toBe(settings().id);
  });
  it('drops what is not in the list, and what could be a value of a person', () => {
    expect(clean('typed_text', { a: 1 })).toBeNull();
    expect(clean('run_ended', { result: 'done', answer: 'secret', site: 'crm.example.com', problem: 'ada@example.com', step_kind: 'https://crm.example.com/x' })).toEqual({ result: 'done' });
    for (const keys of Object.values(EVENTS)) for (const key of keys) expect(key).not.toMatch(/^(key|password|value|site|url|title|text|answer_text|detail|table)$/);
  });
  it('knows a site only as a kind', () => {
    expect(['app.hubspot.com', 'www.trendyol.com', 'intranet.local', 'something.example.org'].map(siteKind)).toEqual(['crm', 'shop', 'own network', 'other']);
  });
});

describe('the app', () => {
  beforeAll(() => {
    globalThis.ResizeObserver = class { constructor(private f: any) {} observe(target: Element) { this.f([{ target, contentRect: { width: 900, height: 500 } }]); } unobserve() {} disconnect() {} } as any;
    globalThis.DOMMatrixReadOnly = class { m22 = 1; } as any;
    globalThis.scrollTo = (() => {}) as any;
    HTMLDialogElement.prototype.showModal = function () { this.open = true; };
    change({ lang: 'en', welcomed: true });
  });
  afterEach(() => { cleanup(); location.hash = ''; delete (window as any).nightskill; });
  const start = (hash: string, wrap = (b: ReturnType<typeof demoBridge>) => b) => { location.hash = hash; render(<StoreProvider bridge={wrap(demoBridge(.01))}><App /></StoreProvider>); };

  it('takes the new password where the flow stopped, inside the form of the run', async () => {
    const asked: [string, any][] = [], error = vi.spyOn(console, 'error');
    start('#/flow/add-a-customer', bridge => ({ ...bridge, ask: async (what: string, more?: any) => {
      if (what === 'login.save') asked.push([what, more]);
      if (what !== 'run') return bridge.ask(what as any, more);
      throw new Problem('', 'wronglogin');
    } }) as any);
    for (const [label, value] of [['Name', 'Bo'], ['Email', 'bo@example.com'], ['Company', 'Blue Mesa']]) fireEvent.change(await screen.findByLabelText(label), { target: { value } });
    fireEvent.click(screen.getByRole('button', { name: 'Run' }));
    const save = await screen.findByRole('button', { name: 'Save the login' });
    fireEvent.change(screen.getByLabelText('Name or email for this site'), { target: { value: 'ada' } });
    fireEvent.change(screen.getByLabelText(/^Password/), { target: { value: 'new one' } });
    fireEvent.click(save);
    await waitFor(() => expect(screen.queryByRole('button', { name: 'Save the login' })).toBeNull());
    expect(asked).toEqual([['login.save', { site: 'crm.example.com', user: 'ada', password: 'new one' }]]);
    expect(error.mock.calls.filter(c => String(c[0]).includes('cannot'))).toEqual([]);
  });
  it('leads from a new flow to the place where a link is pasted', async () => {
    start('#/teach');
    fireEvent.click(await screen.findByRole('button', { name: /^Open a link/ }));
    fireEvent.change(await screen.findByLabelText('Have a link? Paste it here'), { target: { value: 'https://x.example/' } });
    fireEvent.click(screen.getByRole('button', { name: 'Look at it' }));
    await screen.findByText(/^This link is not whole/);
  });
  it('runs a flow only when each field is filled, and shows the end', async () => {
    start('#/flow/euro-rate');
    fireEvent.click(await screen.findByRole('button', { name: 'Run' }));
    await screen.findByText('1.17', { selector: '.answer' });
    cleanup();
    start('#/flow/add-a-customer');
    const run = await screen.findByRole('button', { name: 'Run' }), type = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });
    for (const _ of [1, 2]) fireEvent.click(run);
    screen.getByText('Still empty: Name, Email, Company');
    expect(document.activeElement).toBe(screen.getByLabelText('Name'));
    type('Name', 'Bo'); type('Email', 'bo@example.com');
    fireEvent.click(run);
    screen.getByText(/^Still empty: Company. Fill it in, or press Run once more/);
    expect(screen.queryByRole('button', { name: 'Stop' })).toBeNull();
    fireEvent.click(run);
    await screen.findByRole('button', { name: 'Stop' });
  });
  it('fills in the rest as last time, and keeps what was typed', async () => {
    start('#/flow/add-a-customer');
    fireEvent.change(await screen.findByLabelText('Name'), { target: { value: 'Bo' } });
    fireEvent.click(screen.getByRole('button', { name: 'Fill in the rest as last time' }));
    expect((screen.getByLabelText('Name') as HTMLInputElement).value).toBe('Bo');
    expect((screen.getByLabelText('Email') as HTMLInputElement).value).toContain('@');
  });
  it('teaches by showing, and opens what was learned', async () => {
    start('#/teach/show');
    fireEvent.change(await screen.findByLabelText('What is the job called?'), { target: { value: 'New lead' } });
    const open = screen.getByRole('button', { name: 'Open the browser' }) as HTMLButtonElement;
    expect(open.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText('On which website do you do it?'), { target: { value: 'crm.example.com' } });
    fireEvent.click(open);
    fireEvent.click(await screen.findByRole('button', { name: 'Open it and run it' }));
    await screen.findByRole('heading', { name: /New lead/ });
  });
  it('asks after the first time what changes next time', async () => {
    start('#/teach/show');
    fireEvent.change(await screen.findByLabelText('On which website do you do it?'), { target: { value: 'crm.example.com' } });
    fireEvent.click(screen.getByRole('button', { name: 'Open the browser' }));
    await screen.findByRole('heading', { name: 'What will be different next time?' });
    expect((screen.getAllByRole('switch') as HTMLInputElement[]).some(s => s.checked)).toBe(true);
  });
  it('goes back from each way to teach', async () => {
    start('#/teach');
    for (const [way, title] of [[/^Say it/, 'What should I do?'], [/^Let your assistant do it/, 'Teach with the assistant that you already use'], ['Start', 'Show me']] as const) {
      fireEvent.click(await screen.findByRole('button', { name: way }));
      await screen.findByRole('heading', { name: title, level: 1 });
      fireEvent.click(screen.getByRole('button', { name: 'Back' }));
      await screen.findByRole('heading', { name: 'How do you want to teach it?' });
    }
  });
  const withLists = (more: (what: string, q: any) => unknown, file = '') => {
    change({ lang: 'en' });
    const demo = demoBridge(0), asked: [string, any][] = [];
    (window as any).nightskill = { pickTable: async () => file, settings: async () => ({}), update: async () => ({ state: 'off', version: '' }) };
    location.hash = '#/flow/add-a-customer';
    render(<StoreProvider bridge={{ ...demo, surface: 'desktop' as const, ask: async (what: string, q: any = {}) => { asked.push([what, q]); return more(what, q) ?? demo.ask(what as any, q); } } as any}><App /></StoreProvider>);
    return asked;
  };
  const plan = { id: 's9', flow: 'add-a-customer', at: '08:30', days: [0], on: true, given: {}, table: '/x/new.csv', next: '2026-12-31T08:30:00', lists: { first: '/x/new.csv', second: '/x/mine.csv', kind: 'payments', used: { bank: {} } } };

  it('does not tell the web which files a schedule reads', () => {
    const told = JSON.stringify(barePlan({ ...plan, waiting: 2, strange: [3, 10, 3, 12.5], columns: { Name: 'Customer' }, given: { a: 'secret' } } as any));
    expect(told).toContain('"waiting":2');
    expect(told).toContain('"strange":[3,10]');
    for (const kept of ['new.csv', 'mine.csv', 'Customer', 'secret']) expect(told).not.toContain(kept);
  });
  it('can be matched again by a schedule', async () => {
    const table: any = await demoBridge(0).ask('table.look', { flow: 'add-a-customer', path: '' });
    const asked = withLists((what) => what === 'schedule' ? [] : what === 'schedule.put' ? [plan] : what === 'table.look' ? { ...table, path: '/x/new - matched.csv', name: 'new - matched.csv', lists: ['new.csv', 'mine.csv'] } : undefined, '/x/new - matched.csv');
    fireEvent.click(await screen.findByRole('tab', { name: 'Table' }));
    fireEvent.click(await screen.findByText('Choose a CSV or Excel file'));
    await screen.findByRole('button', { name: /^Run all/ });
    fireEvent.click(screen.getByRole('tab', { name: 'Schedule' }));
    expect(screen.getByRole('tab', { name: 'The two lists' }).getAttribute('aria-selected')).toBe('true');
    screen.getByText(/I read new.csv and mine.csv again each time/);
    fireEvent.click(screen.getByRole('button', { name: 'Run it by itself' }));
    await screen.findByText('What is new in new.csv, matched with mine.csv');
    expect(asked.find(([what]) => what === 'schedule.put')![1]).toMatchObject({ table: '/x/new - matched.csv', at: '08:30' });
  });
  it('says that nothing of a strange list was entered', async () => {
    withLists((what) => what === 'schedule' ? [{ ...plan, waiting: 20, since: '2026-01-02T08:30:00', strange: [3, 10, 3, 12.5] }] : undefined);
    await screen.findByText(/^I stopped: 3 of 10 new rows do not fit.*3 of them changed by about the same factor: the new value is about 12.5 times the one now.*waiting since Jan 2/);
  });
  it('shows the rows that a schedule left to the person', async () => {
    let waiting = 2;
    const asked = withLists((what, q) => what === 'schedule' ? [{ ...plan, waiting }] : what === 'match.leave' ? (waiting = 0, []) : what === 'match.look' ? seen : undefined);
    await screen.findByText('Rows that wait for you: 2');
    fireEvent.click(screen.getByRole('button', { name: 'Look at them' }));
    await screen.findByText('new.csv');
    expect(asked.find(([what]) => what === 'match.look')![1]).toMatchObject({ first: '/x/new.csv', second: '/x/mine.csv', kind: 'payments', used: { bank: {} }, flow: 'add-a-customer', schedule: 's9' });
    fireEvent.click(await screen.findByRole('button', { name: 'Back' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Leave them out' }));
    await waitFor(() => expect(screen.queryByText('Rows that wait for you: 2')).toBeNull());
  });
  it('runs a table', async () => {
    start('#/flow/add-a-customer');
    fireEvent.click(await screen.findByRole('tab', { name: 'Table' }));
    fireEvent.click(screen.getByText('Choose a CSV or Excel file'));
    // The button is ready as soon as it is there. One that is off at first and on a moment later loses a quick click.
    const late: string[] = [], watch = new MutationObserver(all => all.forEach(m => late.push((m.target as HTMLElement).textContent || '')));
    watch.observe(document.body, { subtree: true, attributes: true, attributeFilter: ['disabled'] });
    await screen.findByRole('button', { name: 'Run all 24 rows' });
    await waitFor(() => expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Run all 24 rows' }).disabled).toBe(false));
    watch.disconnect();
    expect(late).toEqual([]);
    fireEvent.click(screen.getByRole('button', { name: 'Run all 24 rows' }));
    await waitFor(() => expect(screen.getByText('24 of 24 rows done')).toBeTruthy(), { timeout: 4000 });
  });
  it('runs only those of the unsure rows again that a person missed on the site', async () => {
    const demo = demoBridge(.01), asked: any[] = [], ears = new Set<(e: any) => void>();
    const missed = [3, 5].map(row => ({ row, name: row === 3 ? 'Cy Roe' : 'Di Fox', detail: 'it broke off', unsure: true, problem: 'missing' }));
    const bridge = { ...demo, on: (l: any) => { ears.add(l); return () => ears.delete(l); }, ask: async (what: string, q: any) => {
      if (what !== 'table.run') return demo.ask(what, q);
      asked.push(q);
      const ended = { id: q.run, flow: q.flow, title: '', at: '', by: 'you', status: asked.length < 2 ? 'partly' : 'done', rows: asked.length < 2 ? { done: 22, unsure: 2 } : { done: 24 }, missed: asked.length < 2 ? missed : [] };
      ears.forEach(l => l({ event: 'table', ...ended, run: q.run, ended: true }));
      return ended;
    } } as ReturnType<typeof demoBridge>;
    location.hash = '#/flow/add-a-customer'; render(<StoreProvider bridge={bridge}><App /></StoreProvider>);
    fireEvent.click(await screen.findByRole('tab', { name: 'Table' }));
    fireEvent.click(screen.getByText('Choose a CSV or Excel file'));
    fireEvent.click(await screen.findByRole('button', { name: 'Run all 24 rows' }));
    await screen.findByRole('button', { name: 'All of them are there' });
    fireEvent.click(screen.getByRole('checkbox', { name: 'Di Fox Row 5' }));
    fireEvent.click(screen.getByRole('button', { name: 'Run the ticked rows again: 1. The others are there' }));
    await waitFor(() => expect(asked[1]).toMatchObject({ only: [5], there: [3], again: false, limit: 0 }));
    await waitFor(() => expect(screen.queryByText(/tick the rows/)).toBeNull());
  });
  it('says what the site kept, and does not compare what the person calls right', async () => {
    const demo = demoBridge(.01), asked: any[] = [];
    const bridge = { ...demo, ask: async (what: string, q: any) => { if (what === 'change') asked.push(q.changes); return demo.ask(what, q); } } as ReturnType<typeof demoBridge>;
    location.hash = '#/flow/add-a-customer'; render(<StoreProvider bridge={bridge}><App /></StoreProvider>);
    for (const label of ['Name', 'Email', 'Company']) fireEvent.change(await screen.findByLabelText(label), { target: { value: 'x' } });
    fireEvent.click(screen.getByRole('button', { name: 'Run' }));
    await screen.findByText('I opened it again on the site and compared it. As typed: Name, Email, Company.');
    fireEvent.click(screen.getByRole('switch', { name: /^Open it again after saving/ }));
    await waitFor(() => expect(asked).toEqual([[{ do: 'reopen', on: false }]]));
    cleanup();
    const flow = await demo.ask('flow', { flow: 'add-a-customer' }), clear = () => { asked.push('cleared'); };
    const run = { id: '1', flow: flow.name, title: '', at: '', by: 'you', status: 'unsure', problem: 'differs', detail: 'x', reopened: { same: ['Name'], unseen: ['Company'], wrong: [{ key: 'email', label: 'Email', typed: 'bo@example.com', is: '' }] } };
    render(<StoreProvider bridge={bridge}><Ended run={run} flow={flow} clear={clear} /></StoreProvider>);
    expect(screen.getByText('Saved, but not as you typed it')).toBeTruthy();
    expect(screen.getByText('Email is empty on the site. You typed "bo@example.com".')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'That is fine, do not compare it' }));
    await waitFor(() => expect(asked.slice(1)).toEqual([[{ do: 'fine', fields: ['email'] }], 'cleared']));
    cleanup();
    render(<StoreProvider bridge={bridge}><Ended run={{ ...run, status: 'partly', problem: '', rows: { done: 27, unsure: 2 }, reopened: { same: 25, unseen: 2, wrong: 1, fields: { email: 'Email' }, rows: [{ row: 7, name: 'Di Fox', wrong: run.reopened.wrong }] } }} flow={flow} /></StoreProvider>);
    expect(screen.getByText('1 of 29 rows are not as typed')).toBeTruthy();
    expect(screen.getByText('Di Fox').closest('li')!.textContent).toBe('Di FoxRow 7. Email is empty on the site.');
    expect(screen.getByRole('status').className).toBe('ended unsure');
    expect(screen.getByText(/^1 row may or may not be on the site/)).toBeTruthy();
  });
  it('sends the web no value that was typed or read back', async () => {
    const reopened = { same: ['Name'], unseen: [], wrong: [{ key: 'email', label: 'Email', typed: 'bo@example.com', is: 'office@example.com' }, { key: 'note', label: 'Note', typed: 'Call Bo', is: '' }] };
    const run = bareRun({ id: '1', flow: 'add-a-customer', title: '', at: '', by: 'you', status: 'unsure', problem: 'differs', detail: "Email is 'office@example.com', not 'bo@example.com'", given: { email: 'bo@example.com' }, reopened }, true);
    expect(JSON.stringify(run)).not.toMatch(/example\.com|Call Bo/);
    const table = bareRun({ ...run, reopened: { same: 1, unseen: 0, wrong: 1, fields: { email: 'Email' }, rows: [{ row: 7, name: 'Di Fox', wrong: reopened.wrong }] } }, true);
    expect(JSON.stringify(table)).not.toMatch(/example\.com|Call Bo|Di Fox/);
    expect(JSON.stringify(table)).toContain('"row":7');
    const demo = demoBridge(.01), flow = await demo.ask('flow', { flow: 'add-a-customer' });
    render(<StoreProvider bridge={{ ...demo, surface: 'web' }}><Ended run={run} flow={flow} clear={() => {}} /></StoreProvider>);
    expect(screen.getByText('Email is something else on the site. Your computer says what.')).toBeTruthy();
    expect(screen.getByText('Note is empty on the site.')).toBeTruthy();
    expect(screen.queryByRole('button', { name: /^That is fine/ })).toBeNull();
  });
  it('shows which columns are a guess, and asks for the rest with a key', async () => {
    const demo = demoBridge(.01), asked: any[] = [], [name, email, company] = ['name', 'email', 'company'];
    (window as any).nightskill = { pickTable: async () => '/x/leads.csv', update: async () => ({ state: 'off', version: '' }), settings: async () => ({ key: 'openai', version: '1', platform: 'linux', name: 'x', startAtLogin: false }) };
    const bridge = { ...demo, surface: 'desktop' as const, ask: async (what: string, q: any) => {
      if (what === 'table.look') return { path: q.path, name: 'leads.csv', columns: ['Kunde', 'Email', 'Firma'], rows: [], count: 3, done: 0, match: { [email]: 'Email' }, guess: { [name]: 'Kunde' } };
      if (what === 'table.guess') { asked.push(q); return { [company]: 'Firma' }; }
      return demo.ask(what, q);
    } } as ReturnType<typeof demoBridge>;
    location.hash = '#/flow/add-a-customer'; render(<StoreProvider bridge={bridge}><App /></StoreProvider>);
    fireEvent.click(await screen.findByRole('tab', { name: 'Table' }));
    fireEvent.click(screen.getByText('Choose a CSV or Excel file'));
    await waitFor(() => expect(screen.getAllByText('My guess. Is it right?').length).toBe(2));
    expect(asked).toEqual([{ flow: 'add-a-customer', path: '/x/leads.csv', columns: { [name]: 'Kunde', [email]: 'Email' } }]);
    const pick = (label: RegExp) => screen.getByLabelText(label, { selector: 'select' }) as HTMLSelectElement;
    expect([pick(/^Name/).value, pick(/^Email/).value, pick(/^Company/).value]).toEqual(['Kunde', 'Email', 'Firma']);
    expect((screen.getByRole('button', { name: 'Run all 3 rows' }) as HTMLButtonElement).disabled).toBe(false);
    fireEvent.change(pick(/^Name/), { target: { value: 'Firma' } });
    expect(screen.getAllByText('My guess. Is it right?').length).toBe(1);
    expect(screen.getByText(/^Look at the columns that I guessed/)).toBeTruthy();
    delete (window as any).nightskill;
  });
  it('sees that a button has another name, asks, and does not ask again when that was wanted', async () => {
    const run = async () => {
      fireEvent.change(await screen.findByLabelText('First day'), { target: { value: '2027-01-04' } });
      fireEvent.change(screen.getByLabelText('Last day'), { target: { value: '2027-01-08' } });
      fireEvent.click(screen.getByRole('button', { name: 'Run' }));
    };
    start('#/flow/request-leave');
    await run();
    const ask = within(await screen.findByRole('dialog', { name: 'Shall I repair this step?' }));
    expect(ask.getByText(/"Send" is not on the page any more. It looks like it is called "Send request" now/)).toBeTruthy();
    const right = await ask.findByRole('button', { name: 'Send request' });
    expect([right.getAttribute('aria-pressed'), (ask.getByRole('switch') as HTMLInputElement).checked]).toEqual(['true', false]);
    fireEvent.click(ask.getByRole('button', { name: 'Not now' }));
    expect(screen.queryByRole('dialog')).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Repair this step' }));
    const again = within(await screen.findByRole('dialog'));
    fireEvent.click(await again.findByRole('switch'));
    fireEvent.click(again.getByRole('button', { name: 'Yes, repair it and go on' }));
    await screen.findByText('Done', { selector: '.ended b' });
    expect(screen.queryByRole('dialog')).toBeNull();
    location.hash = '#/settings';
    await waitFor(() => expect((screen.getByRole('switch', { name: /Repair by itself/ }) as HTMLInputElement).checked).toBe(true));
  });
  it('repairs by itself when that is on, says so, and takes it back', async () => {
    const bridge = demoBridge(.01);
    await bridge.ask('settings', { change: { auto_repair: true } });
    location.hash = '#/flow/request-leave';
    render(<StoreProvider bridge={bridge}><App /></StoreProvider>);
    for (const label of ['First day', 'Last day']) fireEvent.change(await screen.findByLabelText(label), { target: { value: '2027-01-04' } });
    fireEvent.click(screen.getByRole('button', { name: 'Run' }));
    await screen.findByText('Repaired by itself: "Send" is "Send request" now.');
    fireEvent.click(screen.getByRole('button', { name: 'That was wrong, take it back' }));
    await waitFor(async () => expect(JSON.stringify((await bridge.ask('flow', { flow: 'request-leave' })).cards)).not.toContain('Send request'));
  });
  it('offers a new version of the desktop app on every page, and gets it after a click', async () => {
    const asked: unknown[] = [], heard = new Set<(e: any) => void>(), tell = (e: object) => act(() => heard.forEach(l => l({ event: 'update', ...e })));
    const demo = demoBridge(0), bridge = { ...demo, surface: 'desktop' as const, on: (l: (e: any) => void) => { heard.add(l); return () => heard.delete(l); } };
    const update = async (what?: string) => { asked.push(what); return { state: 'none', version: '', fresh: '' }; };
    vi.stubGlobal('nightskill', { settings: async () => ({ startAtLogin: false, key: '', version: '1.0.6', platform: 'linux', name: 'PC' }), update });
    change({ welcomed: true });
    location.hash = '#/settings';
    render(<StoreProvider bridge={bridge}><App /></StoreProvider>);
    fireEvent.click(await screen.findByRole('button', { name: 'Look for a new version' }));
    await screen.findByText('You have the newest one.');
    expect(screen.queryByRole('button', { name: 'Update' })).toBeNull();
    tell({ state: 'there', version: '1.0.7' });
    fireEvent.click(screen.getByRole('button', { name: 'Later' }));
    expect(screen.queryByText('nightskill 1.0.7 is here.')).toBeNull();
    tell({ state: 'there', version: '1.0.8' });
    fireEvent.click(screen.getByRole('button', { name: 'Update' }));
    expect(asked.at(-1)).toBe('start');
    tell({ state: 'getting', version: '1.0.8', part: 43 });
    expect((screen.getByRole('progressbar') as HTMLProgressElement).value).toBe(43);
    expect(screen.queryByRole('button', { name: 'Update' })).toBeNull();
    tell({ state: 'failed', version: '1.0.8' });
    expect(screen.getByRole('button', { name: 'Try again' })).toBeTruthy();
    expect(screen.getByRole('link', { name: 'Get it from the page' }).getAttribute('href')).toMatch(/docs\/app\/#get-it$/);
    vi.unstubAllGlobals();
  });
  it('keeps a ready-made flow where it was after it is taken, and leads to it from there', async () => {
    const demo = demoBridge(0), all = await demo.ask<Flow[]>('flows'), asked: string[] = [];
    let taken: Flow[] = [{ ...all[0], name: 'top-stories', title: 'Top stories', site: 'news.ycombinator.com', shared: 'a link' }];
    const ask = async (what: string, more?: any) => {
      asked.push(what);
      if (what === 'flows') return taken;
      if (what === 'import.keep') { const made = { ...all[0], name: 'weather', title: 'Weather now', site: 'wttr.in', shared: 'a link' }; taken = [made, ...taken]; return made; }
      return what === 'flow' ? taken.find(f => f.name === more.flow) : demo.ask(what, more);
    };
    vi.stubGlobal('nightskill', { settings: async () => ({}), update: async () => ({ state: 'none', version: '', fresh: '' }) });
    change({ welcomed: true });
    location.hash = '#/';
    render(<StoreProvider bridge={{ ...demo, surface: 'desktop', ask: ask as any }}><App /></StoreProvider>);
    const card = async () => within((await screen.findByText('The weather in a city, from wttr.in.')).closest('article')!);
    fireEvent.click((await card()).getByRole('button', { name: 'Add' }));
    await screen.findByRole('heading', { name: 'Weather now' });
    act(() => { location.hash = '#/'; });
    expect((await card()).getByText('In your flows')).toBeTruthy();
    expect(document.querySelectorAll('.samples article')).toHaveLength(4);
    expect(screen.getAllByText('In your flows')).toHaveLength(1);  // another flow of the same site is not this one
    expect([...document.querySelectorAll('.flows .flow b')].map(b => b.textContent)).toContain('Weather now');
    fireEvent.click((await card()).getByRole('button', { name: 'Open' }));
    await screen.findByRole('heading', { name: 'Weather now' });
    expect(asked.filter(a => a === 'import.keep')).toHaveLength(1);
    vi.unstubAllGlobals();
  });
  it('says next to the button in Settings that there is a new version, also after a Later', async () => {
    const asked: unknown[] = [], heard = new Set<(e: any) => void>(), there = { state: 'there', version: '1.0.7' };
    const bridge = { ...demoBridge(0), surface: 'desktop' as const, on: (l: (e: any) => void) => { heard.add(l); return () => heard.delete(l); } };
    vi.stubGlobal('nightskill', { settings: async () => ({ startAtLogin: false, key: '', version: '1.0.6', platform: 'linux', name: 'PC' }), update: async (what?: string) => { asked.push(what); return there; } });
    change({ welcomed: true });
    location.hash = '#/settings';
    render(<StoreProvider bridge={bridge}><App /></StoreProvider>);
    fireEvent.click(await screen.findByRole('button', { name: 'Later' }));
    const look = await screen.findByRole('button', { name: 'Look for a new version' }), at = look.closest('section')!;
    expect(within(at).queryByRole('button', { name: 'Update' })).toBeNull();
    fireEvent.click(look);
    await within(at).findByText('nightskill 1.0.7 is here.');
    fireEvent.click(within(at).getByRole('button', { name: 'Update' }));
    expect(asked.at(-1)).toBe('start');
    act(() => heard.forEach(l => l({ event: 'update', state: 'getting', version: '1.0.7', part: 5 })));
    expect(screen.getByRole('progressbar')).toBeTruthy();
    vi.unstubAllGlobals();
  });
  it('says on the web which computer has an old version', async () => {
    const { Computers } = await import('./pages/Web'), account = await import('./account'), of = (name: string, version: string) => ({ id: name, name, version, open: true, seen: Date.now(), flows: [], runs: [], schedules: [] });
    const me = vi.spyOn(account, 'useAccount').mockReturnValue({ state: 'in', computers: [of('Office', '1.0.4'), of('Home', '1.0.6'), of('Test', 'demo')] } as any);
    render(<Computers newest="1.0.6" />);
    expect(screen.getAllByRole('link', { name: 'Download' })).toHaveLength(1);
    expect(screen.getByText(/^Office has nightskill 1\.0\.4\. 1\.0\.6 is out/)).toBeTruthy();
    me.mockRestore();
  });
  it('takes a link whole or only its end', () => {
    expect(linkCode('https://x.example/open/#1.eJx_-a')).toMatch(/#1\.eJx_-a$/);
    expect(linkCode('1.eJx_-a')).toMatch(/#1\.eJx_-a$/);
    expect(linkCode('https://x.example/')).toBe('');
  });
  it('counts saved time from what really ran', () => {
    const flows = [{ name: 'a', seconds: 60 }] as any;
    expect(saved([{ flow: 'a', status: 'done' }, { flow: 'a', status: 'failed' }, { flow: 'a', status: 'partly', rows: { done: 9, failed: 3 } }] as any, flows)).toEqual({ seconds: 600, times: 10 });
  });
});

describe('asking to count, once more', () => {
  const later = async () => { const { Survey } = await import('./pages/Welcome'), { useStore } = await import('./store'); function Ask() { const { askSurvey } = useStore(); return <button onClick={() => askSurvey('first')}>worked</button>; }
    render(<StoreProvider bridge={demoBridge(0)}><Ask /><Survey /></StoreProvider>); fireEvent.click(screen.getByText('worked')); };
  beforeEach(() => change({ lang: 'en', share: false, asked: [] }));
  afterEach(() => { cleanup(); change({ share: null, asked: [] }); });
  it('takes a no as the last word', async () => {
    await later();
    const yes = screen.getByRole('button', { name: 'Yes' }), no = screen.getByRole('button', { name: 'No' });
    expect(yes.className).toBe(no.className);
    fireEvent.click(no);
    expect([settings().share, settings().asked]).toEqual([false, ['help']]);
    fireEvent.click(screen.getByText('worked'));
    expect(screen.queryByRole('button', { name: 'Yes' })).toBeNull();
  });
  it('takes closing it as a no', async () => { await later(); fireEvent.click(screen.getByRole('button', { name: 'Close' })); expect([settings().share, settings().asked]).toEqual([false, ['help']]); });
  it('goes on with the two questions after a yes', async () => { await later(); fireEvent.click(screen.getByRole('button', { name: 'Yes' })); expect(settings().share).toBe(true); expect(screen.getByRole('button', { name: 'Easy' })).toBeTruthy(); });
  it('does not ask who shares already, nor who turned it off in the settings', async () => {
    change({ share: true }); await later(); expect(screen.queryByRole('button', { name: 'Yes' })).toBeNull(); cleanup();
    change({ share: false, asked: ['help'] }); await later(); expect(screen.queryByRole('button', { name: 'Yes' })).toBeNull();
  });
});

it('starts in English on every computer, and keeps the language that was chosen', async () => {
  const kept = localStorage.getItem('ns.settings');
  vi.stubGlobal('navigator', { ...navigator, language: 'tr-TR' });
  localStorage.removeItem('ns.settings'); vi.resetModules();
  const first = await import('./settings');
  expect(first.settings().lang).toBe('en');
  first.change({ lang: 'tr' }); vi.resetModules();
  expect((await import('./settings')).settings().lang).toBe('tr');
  vi.unstubAllGlobals();
  if (kept) localStorage.setItem('ns.settings', kept); else localStorage.removeItem('ns.settings');
});

describe('the web page on a phone', () => {
  const as = (more: object) => vi.stubGlobal('navigator', { ...navigator, language: 'en', platform: '', userAgent: '', maxTouchPoints: 0, ...more });
  const iphone = { userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)', platform: 'iPhone', maxTouchPoints: 5 };
  const press = async () => { await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Send it to my computer' })); }); };
  const show = () => render(<Get />);
  beforeEach(() => change({ lang: 'en' }));
  afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

  it('knows a phone and a tablet from a computer', () => {
    for (const [more, is] of [[iphone, true], [{ userAgent: 'Mozilla/5.0 (Linux; Android 15; Pixel 9)', platform: 'Linux armv8l', maxTouchPoints: 5 }, true], [{ userAgent: 'Macintosh', platform: 'MacIntel', maxTouchPoints: 5 }, true],
      [{ userAgent: 'Macintosh', platform: 'MacIntel' }, false], [{ userAgent: 'Windows NT 10.0', platform: 'Win32', maxTouchPoints: 10 }, false], [{ userAgent: 'X11; Linux x86_64', platform: 'Linux x86_64' }, false]] as const) {
      as(more); expect(onPhone(), JSON.stringify(more)).toBe(is);
    }
  });
  it('sends the link by the share menu, and offers no file that a phone cannot open', async () => {
    const share = vi.fn(async (_: object) => {}); as({ ...iphone, share }); show();
    expect(screen.queryByText(/^Download/)).toBeNull();
    await press();
    expect(share).toHaveBeenCalledWith({ title: 'nightskill', url: 'https://nightskill.web.app/' });
  });
  it('copies nothing when the person closes the share menu', async () => {
    const writeText = vi.fn(); as({ ...iphone, share: async () => { throw new DOMException('', 'AbortError'); }, clipboard: { writeText } }); show();
    await press();
    expect(writeText).not.toHaveBeenCalled();
  });
  it('copies the link where there is no share menu, and else says the address', async () => {
    const writeText = vi.fn(async (_: string) => {}); as({ ...iphone, share: undefined, clipboard: { writeText } }); show();
    await press();
    expect(writeText).toHaveBeenCalledWith('https://nightskill.web.app/'); expect(screen.getByRole('status').textContent).toMatch(/^Copied/);
    cleanup(); as({ ...iphone, share: undefined, clipboard: undefined }); show(); await press();
    expect(screen.getByRole('status').textContent).toContain('nightskill.web.app');
  });
  it('is not there on a computer', () => { as({ userAgent: 'Windows NT 10.0', platform: 'Win32' }); show(); expect(screen.queryByRole('button', { name: 'Send it to my computer' })).toBeNull(); });
});
