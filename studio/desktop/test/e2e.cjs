// Starts the packed app and walks through it: node test/e2e.cjs <the program> [a folder for pictures].
const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { _electron } = require('playwright');
const { walk } = require('./walk.cjs');

const [program, shots = ''] = process.argv.slice(2);
const data = fs.mkdtempSync(path.join(os.tmpdir(), 'nightskill-'));
const env = { ...process.env, NIGHTSKILL_DATA_DIR: data };
const args = process.platform === 'linux' && !program.startsWith('/opt/') ? ['--no-sandbox'] : []; // the installed package brings its sandbox

/** The engine in the app speaks to an agent, too. */
function tools(engine) {
  return new Promise((resolve, reject) => {
    const child = spawn(engine, ['mcp'], { env, stdio: ['pipe', 'pipe', 'inherit'] }), late = setTimeout(() => { child.kill(); reject(new Error('the tools did not answer')); }, 60_000);
    let said = '';
    child.stdout.on('data', part => {
      said += part;
      if (!said.includes('browser_open')) return;
      clearTimeout(late); child.stdin.end(); resolve();
    });
    const send = message => child.stdin.write(JSON.stringify({ jsonrpc: '2.0', ...message }) + '\n');
    send({ id: 1, method: 'initialize', params: { protocolVersion: '2025-06-18', capabilities: {}, clientInfo: { name: 'test', version: '1' } } });
    send({ method: 'notifications/initialized' });
    send({ id: 2, method: 'tools/list', params: {} });
  });
}

(async () => {
  const began = Date.now(), note = what => console.log(`${((Date.now() - began) / 1000).toFixed(1)} s  ${what}`);
  let app = await _electron.launch({ executablePath: program, args, env });
  const page = await app.firstWindow();
  page.on('pageerror', e => { console.error(e); process.exitCode = 1; });
  page.on('console', m => { if (m.type() === 'error') { console.error('console:', m.text()); process.exitCode = 1; } });
  note('the window is there');
  if (shots) fs.mkdirSync(shots, { recursive: true });
  const table = path.join(data, 'people.csv');
  fs.writeFileSync(table, 'Name,Email\nCy Roe,cy@example.com\nDi Fox,di@example.com\nEd Ray,ed@example.com\n');
  await app.evaluate(({ dialog }, file) => { dialog.showOpenDialog = async () => ({ canceled: false, filePaths: [file] }); }, table);
  await walk(page, { shots, table, data });
  note('walked through');
  assert.equal(await page.evaluate(() => typeof require), 'undefined');
  const resources = await app.evaluate(() => process.resourcesPath);
  await app.close();
  note('closed');
  app = await _electron.launch({ executablePath: program, args, env });
  await (await app.firstWindow()).getByText('Add a customer').first().waitFor();
  await app.close();
  note('and it is all there the next time');
  await tools(path.join(resources, 'engine', process.platform === 'win32' ? 'nightskill-engine.exe' : 'nightskill-engine'));
  note('an assistant gets its tools');
})().catch(e => {
  console.error(e);
  try { console.error(fs.readFileSync(path.join(data, 'studio', 'app.log'), 'utf8')); } catch { /* it did not get that far */ }
  process.exit(1);
});
