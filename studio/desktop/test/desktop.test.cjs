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
const { Update, newer, fileFor } = require('../update.cjs');
const { site } = require('./versions.cjs');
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
  await desk.ask({ do: 'table.guess', flow: 'f' });
  assert.equal(asked.at(-1).key, 'sk-secret-1');
  await desk.ask({ do: 'flows', key: 'x' });
  assert.equal(asked.at(-1).key, undefined);
  const open = new Keep(fresh(), { isEncryptionAvailable: () => false });
  open.setKey('sk-secret-2', 'openai', 'm');
  assert.equal(open.key(), 'sk-secret-2');
  assert.ok(!fs.readFileSync(open.file, 'utf8').includes('sk-secret-2'));
  open.forgetKey();
  assert.equal(open.key(), '');
  const before = asked.length;
  assert.deepEqual(await answers({ engine, keep: open }).ask({ do: 'table.guess', flow: 'f' }), { ok: true, data: {} });
  assert.equal(asked.length, before);
});

test('the system only says something about a flow that ran by itself and did not work', () => {
  const ended = { event: 'run', ended: true, by: 'schedule', flow: 'a b', title: 'Rate $& now', repair: true, status: 'failed' };
  assert.deepEqual(notice(ended, 'xx'), { title: 'Rate $& now stopped', body: 'The site changed a button. Shall I repair the step?', at: '#/flow/a%20b' });
  assert.match(notice(ended, 'tr').title, /durdu$/);
  for (const bad of [{ status: 'failed' }, { status: 'unsure' }, { status: 'partly', missed: [{ row: 2, detail: 'x' }] }]) assert.match(notice({ ...ended, repair: false, ...bad }, 'en').body, /did not work/);
  for (const fine of [{ status: 'done' }, { status: 'partly', missed: [{ row: 2, detail: 'x', empty: 'Note' }] }]) assert.equal(notice({ ...ended, repair: false, ...fine }, 'en'), null);
  assert.deepEqual(notice({ ...ended, repair: false, status: 'done', fresh: 3 }, 'en'), { title: 'Rate $& now: rows wait for you', body: 'Not sure about: 3. Click to look at them.', at: '#/flow/a%20b' });
  assert.equal(notice({ ...ended, repair: false, status: 'done', waiting: 3, fresh: 0, late: 0 }, 'en'), null);
  assert.deepEqual(notice({ ...ended, repair: false, status: 'done', waiting: 3, fresh: 0, late: 2 }, 'en'), { title: 'Rate $& now: rows still wait for you', body: 'Waiting for two days or more: 2. They are not entered until you look at them.', at: '#/flow/a%20b' });
  assert.deepEqual(notice({ ...ended, repair: false, status: 'done', waiting: 30, fresh: 30, late: 0, strange: [9, 30] }, 'en'), { title: 'Rate $& now: nothing was entered', body: 'Too many rows of the new list do not fit: 9 of 30. Click to look at it.', at: '#/flow/a%20b' });
  assert.match(notice({ ...ended, repair: false, status: 'done', waiting: 30, fresh: 0, late: 30, strange: [9, 30] }, 'en').title, /still wait/);
  for (const other of [{ by: 'you' }, { repair: false, status: 'done' }, { ended: undefined }, { event: 'flows' }]) assert.equal(notice({ ...ended, ...other }, 'en'), null);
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

test('a version is newer by its numbers, and each computer gets its own file', () => {
  for (const [a, b, is] of [['1.0.10', '1.0.9', true], ['1.0.9', '1.0.10', false], ['1.0.6', '1.0.6', false], ['2.0.0', '1.9.9', true], ['1.0.6/../x', '1.0.5', false], [undefined, '1.0.5', false]]) assert.equal(newer(a, b), is, `${a} ${b}`);
  assert.equal(fileFor('1.2.3', { platform: 'win32', arch: 'x64' }), 'nightskill-1.2.3-win-x64.exe');
  assert.equal(fileFor('1.2.3', { platform: 'darwin', arch: 'arm64' }), 'nightskill-1.2.3-mac-arm64.dmg');
  assert.equal(fileFor('1.2.3', { platform: 'linux', arch: 'x64', appimage: '/x' }), 'nightskill-1.2.3-linux-x86_64.AppImage');
  assert.equal(fileFor('1.2.3', { platform: 'linux', arch: 'x64' }), 'nightskill-1.2.3-linux-amd64.deb');
});

const system = { platform: 'linux', arch: 'x64', program: '/opt/nightskill/nightskill-desktop', appimage: '' };
async function updating(t, more = {}, content = Buffer.alloc(300_000, 'n')) {
  const there = await site(content, { version: '9.0.0', name: fileFor('9.0.0', more.system || system) }), told = [], put = [], left = [], opened = [];
  t.after(there.close);
  const update = new Update({ version: '1.0.6', feed: `${there.at}/app.json`, files: there.at, folder: path.join(fresh(), 'update'), fetch, tell: e => told.push(e), busy: async () => false, leave: p => left.push(p), open: async f => opened.push(f), system,
    put: { linux: async q => { put.push(fs.readFileSync(q.file)); return q.program; } }, pause: 5, ...more });
  return { there, told, put, left, opened, update };
}

test('a new version comes after a click, when no flow runs, and only the file that the site promised', async t => {
  let runs = 3;
  const u = await updating(t, { busy: async () => runs-- > 0 });
  await u.update.start();
  assert.deepEqual(u.there.asked, [], 'nothing is fetched before there is something');
  assert.deepEqual(await u.update.look(), { state: 'there', version: '9.0.0' });
  await u.update.look();
  assert.equal(u.told.length, 1, 'it is said once');
  assert.deepEqual(u.there.asked, ['/app.json', '/app.json'], 'looking fetches nothing else');
  await Promise.all([u.update.start(), u.update.start()]);
  assert.equal(u.there.asked.length, 3, 'two clicks are one');
  assert.deepEqual([...new Set(u.told.map(e => e.state))], ['there', 'getting', 'waiting', 'putting']);
  assert.equal(u.told.filter(e => e.state === 'getting').at(-1).part, 100);
  assert.deepEqual([u.put[0].length, u.left], [300_000, [system.program]]);

  for (const wrong of [{ sha256: 'a'.repeat(64) }, { size: 1000 }]) {
    const w = await updating(t);
    Object.assign(w.there.promise, wrong);
    await w.update.look(); await w.update.start();
    assert.deepEqual([w.update.now.state, w.put, w.left, w.opened], ['failed', [], [], []], JSON.stringify(wrong));
  }
  for (const bad of [{ version: '1.0.6' }, { version: '1.0.5' }, { version: '../9' }, { files: {} }]) {
    const b = await updating(t);
    b.there.feed = { ...b.there.feed, ...bad };
    assert.equal((await b.update.look()).state, 'none', JSON.stringify(bad));
  }
});

test('an update that the computer refuses changes nothing, and is not fetched twice', async t => {
  const no = Object.assign(new Error('dismissed'), { code: 126 });
  let how = no;
  const u = await updating(t, { put: { linux: async () => { if (how) throw how; return 'x'; } } });
  await u.update.look(); await u.update.start();
  assert.deepEqual([u.update.now.state, u.left], ['there', []]);
  how = null;
  await u.update.start();
  assert.deepEqual([u.left, u.there.asked.length], [['x'], 2]);
  const other = await updating(t, { put: { linux: async () => { throw new Error('no pkexec'); } } });
  await other.update.look(); await other.update.start();
  assert.deepEqual([other.update.now.state, other.opened.length, other.left], ['hand', 1, []]);
});

test('an AppImage is put in the place of the old one', async t => {
  const appimage = path.join(fresh(), 'nightskill.AppImage');
  fs.writeFileSync(appimage, 'old');
  const mine = { ...system, appimage }, u = await updating(t, { system: mine, put: undefined }, Buffer.from('new'));
  await u.update.look(); await u.update.start();
  assert.deepEqual([fs.readFileSync(appimage, 'utf8'), u.left], ['new', [appimage]]);
  if (process.platform !== 'win32') assert.equal(fs.statSync(appimage).mode & 0o777, 0o755);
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
    window.nightskill = { ask: q => window.askDesk(q), on: l => { listen.add(l); return () => listen.delete(l); }, pickTable: async () => file, pathOf: () => '', open: async () => {}, copy: async () => {}, account: async () => '', accountConfig: async () => null, settings: async () => ({ startAtLogin: false, key: '', version: '0', platform: 'test', name: 'PC' }), forgetKey: async () => {}, update: async () => ({ state: 'off', version: '' }) };
  }, table);
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  await walk(page, { shots: process.env.NIGHTSKILL_TEST_SHOTS || '', table, data });
  assert.deepEqual(errors, []);
});
