// @vitest-environment node
import { createServer, type Server } from 'node:http';
import { afterAll, beforeAll, expect, it } from 'vitest';
// @ts-expect-error a plain script
import { TILES, client, make, week } from '../analytics/dashboard.mjs';
import { EVENTS } from './analytics';

// PostHog, as far as the script uses it.
const boards: any[] = [], insights: any[] = [], asked: string[] = [];
let server: Server, base = '';
beforeAll(async () => {
  server = createServer((q, r) => {
    let body = '';
    q.on('data', d => { body += d; });
    q.on('end', () => {
      const path = q.url!.replace('/api/projects/7', ''), data = body && JSON.parse(body), send = (x: unknown) => { r.setHeader('content-type', 'application/json'); r.end(JSON.stringify(x)); };
      asked.push(`${q.method} ${path}`);
      if (q.headers.authorization !== 'Bearer phx_test') { r.statusCode = 401; return send({ detail: 'no' }); }
      if (q.method === 'GET' && path.startsWith('/dashboards/?')) return send({ results: boards });
      if (q.method === 'POST' && path === '/dashboards/') { boards.push({ id: 5, ...data }); return send(boards[0]); }
      if (q.method === 'GET') return send({ ...boards[0], tiles: insights.map(insight => ({ insight })) });
      if (path === '/insights/') { insights.push({ id: insights.length + 1, ...data }); return send(insights.at(-1)); }
      if (q.method === 'PATCH') return send({});
      const query = data.query.query as string;
      send(query.includes('as fresh') ? { columns: ['week', 'fresh', 'open', 'taught', 'ran', 'runs', 'bad', 'downloads'], results: [['now', 12, 30, 9, 8, 40, 4, 55], ['before', 6, 11, 3, 2, 10, 5, 20]] }
        : query.includes('step_kind') ? { columns: ['step', 'problem', 'times'], results: [['login', 'login', 3]] } : { columns: ['source', 'people'], results: [['reddit', 7]] });
    });
  });
  await new Promise<void>(done => server.listen(0, '127.0.0.1', done));
  base = `http://127.0.0.1:${(server.address() as any).port}`;
});
afterAll(() => server.close());
const ask = () => client({ project: '7', key: 'phx_test', send: (url: string, more: any) => fetch(url.replace('https://eu.posthog.com', base), more) });

it('only asks for events and properties that the app sends', () => {
  const always = ['surface', 'version', 'system', 'lang'];
  for (const [name, , { source }] of TILES) {
    expect(source.properties, name).toEqual([expect.objectContaining({ key: 'version' })]);
    const series = source.series || [source.retentionFilter.targetEntity, source.retentionFilter.returningEntity];
    for (const s of series) {
      const event = s.event || s.id;
      expect(EVENTS, name).toHaveProperty(event);
      for (const p of s.properties || []) expect([...EVENTS[event], ...always], name).toContain(p.key);
      if (source.breakdownFilter) expect(EVENTS[event], name).toContain(source.breakdownFilter.breakdown);
    }
  }
});
it('makes the dashboard once, and brings it up to date after that', async () => {
  expect(await make(ask())).toEqual({ id: 5, made: TILES.length, changed: 0 });
  expect(await make(ask())).toEqual({ id: 5, made: 0, changed: TILES.length });
  expect([boards.length, insights.length]).toEqual([1, TILES.length]);
  expect(insights.every(i => i.dashboards[0] === 5)).toBe(true);
});
it('says how the week went', async () => {
  const said = await week(ask());
  expect(said).toMatch(/Ran something that worked\s+8 {3}\(2 the week before\)/);
  expect(said).toContain('Runs that failed: 10% (50% the week before)');
  expect(said).toContain('login: login, 3 times');
  expect(said).toContain('reddit: 7');
});
it('needs a project, and says what PostHog answered', async () => {
  expect(() => client({ project: 'x' })).toThrow('POSTHOG_PROJECT');
  await expect(client({ project: '7', key: 'bad', send: (url: string, more: any) => fetch(url.replace('https://eu.posthog.com', base), more) })('GET', '/dashboards/?limit=100')).rejects.toThrow('401');
});
