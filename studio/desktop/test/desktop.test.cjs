// Without a window: the parts of the desktop app, and the app's page in a browser with the real engine behind it.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const os = require('node:os');
const path = require('node:path');
const { test } = require('node:test');
const { Engine, command } = require('../engine.cjs');
const { Keep } = require('../keep.cjs');
const { answers } = require('../answers.cjs');
const { signIn } = require('../account.cjs');
const { notice } = require('../notice.cjs');
const { walk } = require('./walk.cjs');

const fresh = () => fs.mkdtempSync(path.join(os.tmpdir(), 'nightskill-'));
const lock = { isEncryptionAvailable: () => true, encryptString: s => Buffer.from([...s].reverse().join('')), decryptString: b => [...String(b)].reverse().join('') };
const node = script => [process.execPath, '-e', script, '--'];

test('the key is only written when it can be locked, and never goes to the window', async () => {
  const folder = fresh(), asked = [];
  const engine = { ask: async q => { asked.push(q); return q.key === 'bad' ? { ok: false, problem: 'wrong_key' } : { ok: true, data: { provider: 'anthropic', model: 'm' } }; } };
  const keep = new Keep(folder, lock), desk = answers({ engine, keep });
  assert.equal((await desk.ask({ do: 'say', words: 'x' })).problem, 'wrong_key');
  assert.equal((await desk.ask({ do: 'key.save', key: 'bad' })).ok, false);
  assert.equal(keep.key(), '');
  const said = await desk.ask({ do: 'key.save', key: 'sk-secret-1' });
  assert.ok(!JSON.stringify(said).includes('secret'));
  assert.ok(!fs.readFileSync(path.join(folder, 'app.json'), 'utf8').includes('sk-secret-1'));
  await new Keep(folder, lock) && await answers({ engine, keep: new Keep(folder, lock) }).ask({ do: 'say', words: 'x' });
  assert.deepEqual([asked.at(-1).key, asked.at(-1).provider], ['sk-secret-1', 'anthropic']);
  await desk.ask({ do: 'flows', key: 'x' });
  assert.equal(asked.at(-1).key, undefined);
  const open = new Keep(fresh(), { isEncryptionAvailable: () => false });
  open.setKey('sk-secret-2', 'openai', 'm');
  assert.equal(open.key(), 'sk-secret-2');
  assert.ok(!fs.readFileSync(open.file, 'utf8').includes('sk-secret-2'));
  open.forgetKey();
  assert.equal(open.key(), '');
});

test('the system only says something about a flow that ran by itself and can be repaired', () => {
  const ended = { event: 'run', ended: true, by: 'schedule', flow: 'a b', title: 'Rate $& now', repair: true, status: 'failed' };
  assert.deepEqual(notice(ended, 'xx'), { title: 'Rate $& now stopped', body: 'The site changed a button. Shall I repair the step?', at: '#/flow/a%20b' });
  assert.match(notice(ended, 'tr').title, /durdu$/);
  for (const other of [{ by: 'you' }, { repair: false }, { ended: undefined }, { event: 'flows' }]) assert.equal(notice({ ...ended, ...other }, 'en'), null);
});

test('an engine that ends is started again, and nobody waits for it', async () => {
  const events = [], engine = new Engine(node("process.stdin.on('data', d => { const q = JSON.parse(d); if (q.do === 'end') process.exit(3); console.log(JSON.stringify({ id: q.id, ok: true, data: process.pid })); })"), { tell: e => events.push(e) });
  const first = await engine.ask({ do: 'who' });
  assert.equal((await engine.ask({ do: 'end' })).ok, false);
  await new Promise(done => setTimeout(done, 700));
  const second = await engine.ask({ do: 'who' });
  assert.ok(second.ok && second.data !== first.data);
  assert.deepEqual(events, [{ event: 'flows' }]);
  await engine.end();
  assert.equal((await engine.ask({ do: 'who' })).ok, false);
});

test('signing in takes a token only from the site, and only with the right secret', async () => {
  const site = 'https://app.example.com';
  let address;
  const token = signIn({ site, open: url => { address = url; }, wait: 10_000 });
  while (!address) await new Promise(done => setTimeout(done, 5));
  const [, port, state] = address.match(/#\/connect\/(\d+)\/([\w-]+)$/);
  const form = fields => String(new URLSearchParams(fields));
  const post = (body, headers = {}, method = 'POST') => new Promise((done, fail) => {
    const request = http.request({ host: '127.0.0.1', port, path: '/signed-in', method, headers: { origin: site, 'content-type': 'application/x-www-form-urlencoded', ...headers } }, r => { r.resume(); r.on('end', () => done(r)); });
    request.on('error', fail); request.end(body);
  });
  assert.equal((await post(form({ state, token: 't' }), { origin: 'https://evil.example' })).statusCode, 403);
  assert.equal((await post(form({ state, token: 't' }), { host: 'evil.example' })).statusCode, 403);
  assert.equal((await post(form({ state: 'x', token: 't' }))).statusCode, 403);
  assert.equal((await post('')).statusCode, 403);
  assert.equal((await post('', {}, 'GET')).statusCode, 404);
  assert.equal((await post(form({ state, token: 'the token', lang: 'tr' }))).statusCode, 200);
  assert.equal(await token, 'the token');
  await assert.rejects(signIn({ site, open: () => {}, wait: 50 }));
});

test('the page of the app with the real engine', { timeout: 110_000 }, async t => {
  const { chromium } = require('playwright'), ui = path.join(__dirname, '..', 'ui');
  if (!fs.existsSync(path.join(ui, 'index.html'))) return t.skip('npm run desktop makes the page first');
  const data = fresh(), table = path.join(data, 'people.csv');
  fs.writeFileSync(table, 'Name,Email\nCy Roe,cy@example.com\nDi Fox,di@example.com\nEd Ray,ed@example.com\n');
  let page;
  const engine = new Engine(command(''), { env: { NIGHTSKILL_DATA_DIR: data, NIGHTSKILL_STUDIO_HEADLESS: '1' }, tell: event => { desk.heard(event); page?.evaluate(e => window.hear?.(e), event).catch(() => {}); } });
  const desk = answers({ engine, keep: new Keep(data, lock) });
  const types = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.woff2': 'font/woff2', '.svg': 'image/svg+xml' };
  const server = http.createServer((q, r) => { const file = path.join(ui, q.url === '/' ? 'index.html' : q.url); r.writeHead(200, { 'content-type': types[path.extname(file)] || '' }); r.end(fs.readFileSync(file)); });
  await new Promise(done => server.listen(0, '127.0.0.1', done));
  const browser = await chromium.launch(process.env.NIGHTSKILL_TEST_CHROME ? { executablePath: process.env.NIGHTSKILL_TEST_CHROME } : { channel: process.env.NIGHTSKILL_TEST_CHANNEL });
  t.after(async () => { await browser.close(); server.close(); await engine.end(); });
  page = await browser.newPage({ viewport: { width: 1280, height: 820 } });
  const errors = [];
  page.on('pageerror', e => errors.push(String(e)));
  await page.exposeFunction('askDesk', q => desk.ask(q));
  await page.addInitScript(file => {
    const listen = new Set();
    window.hear = e => listen.forEach(l => l(e));
    window.nightskill = { ask: q => window.askDesk(q), on: l => { listen.add(l); return () => listen.delete(l); }, pickTable: async () => file, pathOf: () => '', open: async () => {}, copy: async () => {}, account: async () => '', accountConfig: async () => null, settings: async () => ({ startAtLogin: false, key: '', version: '0', platform: 'test', name: 'PC' }), forgetKey: async () => {} };
  }, table);
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  await walk(page, { shots: process.env.NIGHTSKILL_TEST_SHOTS || '', table, data });
  assert.deepEqual(errors, []);
});
