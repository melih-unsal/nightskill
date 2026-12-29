const { app, BrowserWindow, Menu, Notification, Tray, clipboard, dialog, ipcMain, nativeImage, net, protocol, safeStorage, session, shell } = require('electron');
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { Engine, command } = require('./engine.cjs');
const { Keep } = require('./keep.cjs');
const { answers } = require('./answers.cjs');
const { signIn } = require('./account.cjs');
const { notice } = require('./notice.cjs');
const { Update, newer } = require('./update.cjs');

const HOME = 'app://nightskill/', SITE = 'https://nightskill.web.app';
const UI = path.join(__dirname, 'ui');
const folder = path.join(process.env.NIGHTSKILL_DATA_DIR || path.join(os.homedir(), '.nightskill'), 'studio');
let window = null, tray = null, engine = null, quitting = false;
const log = text => { try { const file = path.join(folder, 'app.log'); fs.mkdirSync(folder, { recursive: true }); if (fs.existsSync(file) && fs.statSync(file).size > 1e6) fs.renameSync(file, `${file}.1`); fs.appendFileSync(file, `${new Date().toISOString()} ${text}\n`); } catch { /* no log */ } };

if (process.env.NIGHTSKILL_DATA_DIR) app.setPath('userData', path.join(process.env.NIGHTSKILL_DATA_DIR, 'window'));
protocol.registerSchemesAsPrivileged([{ scheme: 'app', privileges: { standard: true, secure: true, supportFetchAPI: true } }]);
if (!app.requestSingleInstanceLock()) app.quit();
else app.whenReady().then(start);
app.on('second-instance', show);
app.on('activate', show);
app.on('window-all-closed', () => { /* it stays in the tray for what runs by itself */ });
app.on('before-quit', async e => { if (quitting) return; e.preventDefault(); quitting = true; await engine?.end(); app.quit(); });

// What an agent starts. A Store app moves with each version, so there it is the name that Windows keeps for it (see appxmanifest.xml).
const forAgents = () => process.windowsStore ? ['nightskill-engine.exe', 'mcp'] : [...command(process.resourcesPath), 'mcp'];

const POLICY = "default-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self' data:; img-src 'self' data: https://*.googleusercontent.com; " +
  "connect-src 'self' https://*.googleapis.com https://eu.i.posthog.com https://nightskill.web.app; object-src 'none'; base-uri 'none'; frame-src 'none'; form-action 'none'";

// A test brings its own versions, from this computer only.
const tried = /^http:\/\/127\.0\.0\.1:\d+$/.exec(process.env.NIGHTSKILL_TEST_UPDATES || '')?.[0];
const LOOK = 6 * 3600_000;

/** The Store brings new versions itself, and a copy that runs from the code has none. */
function updates(keep, tell) {
  if (process.windowsStore || !(app.isPackaged || tried)) return null;
  const update = new Update({
    version: app.getVersion(), feed: `${tried || SITE}/app.json`, ...(tried && { files: tried }), folder: path.join(folder, 'update'), log, tell, fetch: (...a) => net.fetch(...a),
    system: { platform: process.platform, arch: process.arch, program: process.execPath, appimage: process.env.APPIMAGE || '' },
    busy: async () => !!(await engine.ask({ do: 'busy' })).data,
    open: async file => { const wrong = await shell.openPath(file); if (wrong) throw new Error(wrong); },
    leave: program => {
      // An AppImage is gone with the app, so something else has to wait for its end.
      if (program && program === process.env.APPIMAGE) spawn('/bin/sh', ['-c', 'while kill -0 "$0" 2>/dev/null; do sleep 0.2; done; exec "$1"', String(process.pid), program], { detached: true, stdio: 'ignore' }).unref();
      else if (program) app.relaunch({ execPath: program, args: [] });
      app.quit();
    },
  });
  const look = () => update.look().catch(e => log(`update: ${e.message}`));
  setTimeout(look, 4000);
  setInterval(look, LOOK);
  update.fresh = newer(app.getVersion(), keep.now.version || '') ? app.getVersion() : '';
  return update;
}

function start() {
  log(`started ${app.getVersion()}, process ${process.pid}`);
  protocol.handle('app', async request => {
    const asked = decodeURIComponent(new URL(request.url).pathname), file = path.join(UI, asked === '/' ? 'index.html' : asked);
    if (!file.startsWith(UI + path.sep)) return new Response('', { status: 404 });
    const found = await net.fetch(pathToFileURL(file).href).catch(() => new Response('', { status: 404 }));
    const headers = new Headers(found.headers);
    headers.set('content-security-policy', POLICY);
    return new Response(found.body, { status: found.status, headers });
  });
  session.defaultSession.setPermissionRequestHandler((_, what, answer) => answer(what === 'clipboard-sanitized-write'));

  const keep = new Keep(folder, safeStorage);
  engine = new Engine(command(process.resourcesPath), { env: { NIGHTSKILL_STUDIO_COMMAND: JSON.stringify(forAgents()) }, log, tell: event => { desk.heard(event); window?.webContents.send('event', event); ask(notice(event, keep.now.lang)); } });
  const desk = answers({ engine, keep }), update = updates(keep, event => window?.webContents.send('event', event));
  if (keep.now.version !== app.getVersion()) keep.save({ version: app.getVersion() });
  const from = handler => (event, ...args) => { if (new URL(event.senderFrame.url).origin !== new URL(HOME).origin) throw new Error('not from the app'); return handler(...args); };
  const handle = (name, handler) => ipcMain.handle(name, from(handler));

  handle('ask', q => desk.ask(q));
  handle('account', () => signIn({ site: SITE, open: url => shell.openExternal(url) }));
  // The public settings of the account, from the site. The last ones are kept, so that signing in is no surprise without the internet.
  handle('account-config', async () => {
    try {
      const said = await net.fetch(`${SITE}/__/firebase/init.json`, { signal: AbortSignal.timeout(8000) });
      if (said.ok) keep.save({ account: await said.json() });
    } catch { /* offline */ }
    return keep.now.account || null;
  });
  handle('pick-table', async () => (await dialog.showOpenDialog(window, { properties: ['openFile'], filters: [{ name: 'CSV, Excel', extensions: ['csv', 'xlsx', 'xlsm', 'tsv'] }] })).filePaths[0] || '');
  handle('open', async file => { if (typeof file === 'string' && /\.(csv|tsv|xlsx)$/i.test(file) && fs.existsSync(file)) await shell.openPath(file); });
  handle('copy', text => clipboard.writeText(String(text)));
  handle('update', async what => {
    if (!update) return { state: 'off', version: '' };
    if (what === 'look') await update.look();
    if (what === 'start') void update.start();
    const { fresh } = update;
    update.fresh = '';
    return { ...update.now, fresh };
  });
  handle('forget-key', () => keep.forgetKey());
  // What the window keeps goes to the disk at once: the browser waits for a while, and a computer that is switched off does not.
  handle('kept', () => { window?.webContents.session.flushStorageData(); });
  handle('settings', (change = {}) => {
    if (typeof change.lang === 'string') { keep.save({ lang: change.lang }); menu(change.lang); }
    if (typeof change.startAtLogin === 'boolean') {
      if (process.windowsStore) shell.openExternal('ms-settings:startupapps');
      else app.setLoginItemSettings({ openAtLogin: change.startAtLogin, args: ['--hidden'] });
    }
    return { startAtLogin: app.getLoginItemSettings({ args: ['--hidden'] }).openAtLogin, key: keep.key() ? keep.now.provider || 'yes' : '', keeps: safeStorage.isEncryptionAvailable(), version: app.getVersion(), platform: process.platform, name: os.hostname() };
  });

  const icon = nativeImage.createFromPath(path.join(__dirname, 'build', process.platform === 'darwin' ? 'trayTemplate.png' : 'tray.png'));
  try { tray = new Tray(icon); tray.setToolTip('nightskill'); tray.on('click', show); menu(keep.now.lang); } catch (e) { log(`no tray: ${e}`); }
  if (process.platform !== 'darwin') Menu.setApplicationMenu(null);
  if (!process.argv.includes('--hidden')) show();
}

let asking = null; // kept, or a click on it may be lost
function ask(what) {
  if (!what || window?.isFocused() || !Notification.isSupported()) return;
  asking = new Notification({ title: what.title, body: what.body, icon: path.join(__dirname, 'build', 'icon.png') });
  asking.on('click', () => { show(); window?.loadURL(HOME + what.at); });
  asking.show();
}

function menu(lang) {
  const [open, quit] = lang === 'tr' ? ['nightskill\'i a\u00e7', '\u00c7\u0131k'] : ['Open nightskill', 'Quit'];
  tray?.setContextMenu(Menu.buildFromTemplate([{ label: open, click: show }, { type: 'separator' }, { label: quit, click: () => app.quit() }]));
}

function show() {
  if (window) { if (window.isMinimized()) window.restore(); window.show(); return window.focus(); }
  if (!app.isReady() || quitting) return;
  window = new BrowserWindow({ width: 1280, height: 840, minWidth: 380, minHeight: 520, backgroundColor: '#2b2796', title: 'nightskill', icon: path.join(__dirname, 'build', 'icon.png'),
    webPreferences: { preload: path.join(__dirname, 'preload.cjs'), contextIsolation: true, sandbox: true, nodeIntegration: false } });
  window.webContents.setWindowOpenHandler(({ url }) => { if (/^https:\/\//.test(url)) shell.openExternal(url); return { action: 'deny' }; });
  window.webContents.on('will-navigate', (event, url) => { if (!url.startsWith(HOME)) event.preventDefault(); });
  // The window goes, the app stays in the tray, if there is one.
  window.on('close', event => { if (!quitting && tray) { event.preventDefault(); window.hide(); } });
  window.on('closed', () => { window = null; if (!tray) app.quit(); });
  window.loadURL(HOME);
}
