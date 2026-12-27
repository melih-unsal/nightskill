// The web app as a person uses it, in a real browser with the Firebase emulators: npm --prefix studio/firebase run test:web, after npm run build and npm run desktop.
const http = require('node:http'), fs = require('node:fs'), path = require('node:path'), assert = require('node:assert');
const { chromium } = require('playwright');
const { signIn } = require('../desktop/account.cjs');
const DIST = path.join(__dirname, '..', 'dist'), CONFIG = { apiKey: 'x', projectId: 'demo-nightskill', authDomain: '127.0.0.1', emulator: true };
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml' };

(async () => {
  const server = http.createServer((q, r) => {
    const at = q.url.split('?')[0];
    if (at === '/__/firebase/init.json') { r.setHeader('content-type', 'application/json'); return r.end(JSON.stringify(CONFIG)); }
    const file = path.join(DIST, at === '/' ? 'index.html' : path.normalize(at));
    if (!file.startsWith(DIST) || !fs.existsSync(file)) { r.statusCode = 404; return r.end(); }
    r.setHeader('content-type', TYPES[path.extname(file)] || 'application/octet-stream'); r.end(fs.readFileSync(file));
  });
  await new Promise(done => server.listen(0, '127.0.0.1', done));
  const site = `http://127.0.0.1:${server.address().port}`, browser = await chromium.launch(process.env.NIGHTSKILL_TEST_CHANNEL ? { channel: process.env.NIGHTSKILL_TEST_CHANNEL } : {}), wrong = [];
  // The page of the emulator that stands in for Google.
  const google = async (page, press) => {
    const [popup] = await Promise.all([page.waitForEvent('popup'), press()]);
    popup.on('pageerror', () => {});
    popup.setDefaultTimeout(8000);
    const known = popup.locator('.js-reuse-account', { hasText: 'ada@example.com' });
    await popup.waitForLoadState('load');
    if (await known.count()) return known.first().click();
    await popup.locator('#add-account-button').click();
    await popup.fill('#email-input', 'ada@example.com');
    await popup.fill('#display-name-input', 'Ada');
    await popup.click('#sign-in');
  };
  const shots = process.env.SHOTS, shot = async (page, name) => { if (shots) await page.screenshot({ path: path.join(shots, `${name}.png`) }); };
  try {
    const context = await browser.newContext({ locale: 'en-US', viewport: { width: 1280, height: 840 } }), page = await context.newPage();
    await context.route(/unpkg\.com|fonts\.googleapis\.com|apis\.google\.com/, route => (/apis/.test(route.request().url()) ? route.continue() : route.abort())); // only the looks of that page
    page.on('pageerror', e => wrong.push(e.message));
    await page.goto(site);
    await page.getByRole('button', { name: 'No', exact: true }).click(); // counting
    await google(page, () => page.getByRole('button', { name: 'Sign in with Google' }).click());
    await page.locator('.empty').waitFor();
    await shot(page, 'web-none');
    console.log('signed in on the web, no computer yet');

    // The desktop app: its own page, with the window API that main.cjs gives it. The real sign-in on the loopback address gets the token from a second page.
    const desk = await (await browser.newContext({ locale: 'en-US' })).newPage();
    desk.setDefaultTimeout(10_000); page.setDefaultTimeout(10_000);
    desk.on('pageerror', e => { wrong.push(e.message); console.error(e.message); });
    await desk.exposeFunction('signInHere', () => signIn({ site, open: async url => {
      const connect = await context.newPage();
      await connect.goto(url);
      await google(connect, () => connect.getByRole('button', { name: 'Sign in with Google' }).click());
      await connect.getByText('You can close this tab').waitFor();
      await connect.close();
    } }));
    await desk.addInitScript(({ config }) => {
      const card = (id, kind, item) => ({ id, kind, loop: '', steps: [0], sends: false, items: [{ step: 0, kind, ...item }] });
      let title = 'Add a customer', auto = false, repair = null;
      const names = [{ pick: 0, name: 'Save customer' }, { pick: 1, name: 'SECRET VALUE' }];
      const flow = () => ({ name: 'add-a-customer', title, description: '', site: 'crm.example.com', hosts: ['crm.example.com'], acts: true, by: 'you', shared: '', login: false, seconds: 40, repair,
        inputs: [{ name: 'name', label: 'Name', description: '', example: 'SECRET VALUE', list: false }],
        cards: [card('c0', 'open', { host: 'crm.example.com', path: '/' }), card('c1', 'fill', { label: 'Name', input: 'name', value: 'SECRET VALUE' })] });
      let listeners = []; const runs = []; window.asked = [];
      const does = { flows: () => [flow()], history: () => runs, schedule: () => [], logins: () => [], agents: () => [], hello: () => ({}),
        settings: q => { if (q.change) auto = q.change.auto_repair; return { auto_repair: auto }; },
        'repair.look': () => ({ ...repair, picture: 'SECRET VALUE', given: { name: 'SECRET VALUE' }, controls: [], names: names.slice(0, 1) }),
        'repair.put': () => { repair = null; return flow(); },
        break: () => { repair = { id: 'x1', step: 0, label: 'Save', kind: 'click', front: false, guess: 'Save customer', pick: 0, names }; listeners.forEach(l => l({ event: 'flows' })); },
        run: q => { const run = { id: 'r1', flow: q.flow, title, at: new Date().toISOString(), by: q.by, status: 'done', seconds: 1, answer: 'SECRET ANSWER', given: q.given }; runs.unshift(run); setTimeout(() => listeners.forEach(l => l({ event: 'run', ended: true, ...run })), 0); return run; },
        change: q => { title = q.changes[0].title; setTimeout(() => listeners.forEach(l => l({ event: 'flows' })), 0); return flow(); } };
      localStorage.setItem('ns.settings', JSON.stringify({ welcomed: true, share: false, lang: 'en' }));
      window.nightskill = new Proxy({ ask: async q => { window.asked.push(q); return { ok: true, data: does[q.do] ? does[q.do](q) : null }; }, on: l => { listeners.push(l); return () => {}; },
        settings: async () => ({ key: '', version: '1.0.0', platform: 'linux', name: 'Office PC' }), accountConfig: async () => config, update: async () => ({ state: 'none', version: '' }), account: () => window.signInHere() }, { get: (t, k) => t[k] || (async () => null) });
    }, { config: CONFIG });
    await desk.goto(`${site}/#/settings`);
    await shot(desk, 'desk');
    await desk.getByRole('button', { name: 'Sign in with Google' }).click();
    await desk.getByText('ada@example.com').waitFor();
    console.log('signed in on the computer, through the browser');

    await page.getByText('Office PC').waitFor();
    await page.getByText('Add a customer').first().click();
    await shot(page, 'web-flow');
    await page.getByRole('textbox', { name: 'Name' }).fill('Bo Lee');
    await page.getByRole('button', { name: 'Run', exact: true }).click();
    await page.locator('aside').getByText('Done').first().waitFor();
    const run = (await desk.evaluate(() => window.asked)).find(q => q.do === 'run');
    assert.deepEqual(run.given, { name: 'Bo Lee' });
    assert.equal(run.by, 'web');
    const seen = await page.content();
    for (const secret of ['SECRET VALUE', 'SECRET ANSWER']) assert(!seen.includes(secret), secret);
    await shot(page, 'web-ran');
    console.log('started on the web, done on the computer');

    // The button has another name now. The web asks, too, and the computer does it.
    await desk.evaluate(() => window.nightskill.ask({ do: 'break' }));
    const ask = page.getByRole('dialog', { name: 'Shall I repair this step?' });
    await ask.getByText('It looks like it is called "Save customer" now').waitFor();
    await ask.getByRole('switch').check();
    await shot(page, 'web-repair');
    for (const secret of ['SECRET VALUE', 'SECRET ANSWER']) assert(!(await page.content()).includes(secret), secret);
    await ask.getByRole('button', { name: 'Yes, repair it', exact: true }).click();
    await ask.waitFor({ state: 'detached' });
    await page.waitForFunction(() => !document.querySelector('dialog'));
    const asked = await desk.evaluate(() => window.asked), put = asked.find(q => q.do === 'repair.put');
    assert.deepEqual([put.look, put.pick], ['x1', 0]);
    assert.ok(asked.some(q => q.do === 'settings' && q.change?.auto_repair === true));
    assert.equal(asked.filter(q => q.do === 'run').length, 1, 'what was done is not done once more');
    console.log('repaired from the web, on the computer');

    await page.goto(`${site}/#/settings`);
    assert.equal(await page.getByRole('switch', { name: /Repair by itself/ }).isChecked(), true);
    await page.getByRole('button', { name: /^Delete my account/ }).click();
    await page.locator('dialog').waitFor();
    await shot(page, 'web-delete');
    await page.locator('dialog').getByRole('button', { name: 'Yes' }).click();
    await page.getByRole('button', { name: 'Try the demo' }).waitFor();
    console.log('account deleted, back at the first page');
    assert.deepEqual(wrong, []);
  } finally { await browser.close(); server.close(); server.closeAllConnections(); }
})().catch(e => { console.error(e); process.exit(1); });
