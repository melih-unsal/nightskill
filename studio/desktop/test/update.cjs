// Starts the installed app, clicks Update, and waits until the new one is in its place and open: node test/update.cjs <the program> <the package> [a folder for pictures].
// The package is offered as version 99.0.0. That it was really put there is seen from the files, which are other ones afterwards.
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { _electron } = require('playwright');
const { fileFor } = require('../update.cjs');
const { site } = require('./versions.cjs');

const [program, file, shots = ''] = process.argv.slice(2), windows = process.platform === 'win32';
// The installer of Windows opens the app like a click in the menu does, without the settings of this test. So there the app has its usual folder, which has to be empty.
const data = windows ? path.join(os.homedir(), '.nightskill') : fs.mkdtempSync(path.join(os.tmpdir(), 'nightskill-'));
if (windows && fs.existsSync(path.join(data, 'studio'))) throw new Error(`${data} is in use, and this test would change it`);
const appimage = program.endsWith('.AppImage') ? program : '';
const resources = process.platform === 'darwin' ? path.join(program, '../../Resources') : path.join(path.dirname(program), 'resources');
const inside = appimage || path.join(resources, 'app.asar'), which = () => { const s = fs.statSync(inside, { bigint: true }); return `${s.ino} ${s.birthtimeNs}`; };
const log = () => { try { return fs.readFileSync(path.join(data, 'studio', 'app.log'), 'utf8'); } catch { return ''; } };
const started = () => [...log().matchAll(/started (\S+), process (\d+)/g)].map(m => Number(m[2]));
const until = async (what, is, seconds) => { for (const end = Date.now() + seconds * 1000; Date.now() < end; await new Promise(done => setTimeout(done, 250))) if (is()) return; throw new Error(`not in ${seconds} s: ${what}`); };

(async () => {
  const system = { platform: process.platform, arch: process.arch, appimage }, there = await site(fs.readFileSync(file), { version: '99.0.0', name: fileFor('99.0.0', system) });
  const env = { ...process.env, ...(!windows && { NIGHTSKILL_DATA_DIR: data }), NIGHTSKILL_TEST_UPDATES: there.at }, before = which();
  const app = await _electron.launch({ executablePath: program, env, args: process.env.ELECTRON_DISABLE_SANDBOX ? ['--no-sandbox'] : [] }), page = await app.firstWindow();
  page.setDefaultTimeout(20_000);
  await page.getByRole('button', { name: 'Start', exact: true }).click();
  await page.getByText('nightskill 99.0.0 is here.').waitFor();
  if (shots) { fs.mkdirSync(shots, { recursive: true }); await page.screenshot({ path: path.join(shots, 'update.png') }); }
  const first = started()[0], began = Date.now(), alive = pid => { try { return process.kill(pid, 0); } catch { return false; } };
  let wrong = '';
  page.getByText(/did not work|another window/).waitFor({ timeout: 150_000 }).then(() => { wrong = 'the update did not work'; }, () => {});
  await page.getByRole('button', { name: 'Update', exact: true }).click();
  await until('the old one closes', () => { if (wrong) throw new Error(wrong); return !alive(first); }, 150);
  console.log(`closed after ${((Date.now() - began) / 1000).toFixed(1)} s`);
  await until('the new one opens', () => started().length > 1, 120);
  const next = started().at(-1);
  assert.notEqual(next, first);
  assert.notEqual(which(), before, 'the files are the new ones');
  await new Promise(done => setTimeout(done, 4000));
  assert.ok(alive(next), 'and it stays open');
  process.kill(next);
  await there.close();
  console.log(`the new one is open after ${((Date.now() - began) / 1000).toFixed(1)} s`);
  process.exit(0);
})().catch(e => {
  console.error(e); console.error(log());
  if (windows) console.error(execFileSync('tasklist', { encoding: 'utf8' }).split('\n').filter(l => /nightskill|powershell|explorer/i.test(l)).join('\n'));
  process.exit(1);
});
