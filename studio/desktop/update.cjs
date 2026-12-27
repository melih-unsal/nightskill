// The newest version of the app: whether there is one, getting it, and putting it in the place of this one. It only starts after a click.
// The site says which version is the newest and what its files must be, and the files come from the releases. Both have to agree.
const { createHash } = require('node:crypto');
const { execFile, spawn } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');

const FILES = 'https://github.com/melih-unsal/nightskill/releases/download', STALLED = 60_000;
const parts = v => /^\d+\.\d+\.\d+$/.test(v) ? v.split('.').map(Number) : null;

function newer(a, b) {
  const x = parts(a), y = parts(b);
  if (!x || !y) return false;
  for (let n = 0; n < 3; n++) if (x[n] !== y[n]) return x[n] > y[n];
  return false;
}

/** What this computer needs. */
function fileFor(version, { platform, arch, appimage }) {
  if (platform === 'win32') return `nightskill-${version}-win-x64.exe`;
  if (platform === 'darwin') return `nightskill-${version}-mac-${arch}.dmg`;
  return `nightskill-${version}-linux-${appimage ? 'x86_64.AppImage' : 'amd64.deb'}`;
}

const run = (program, args) => new Promise((done, fail) => execFile(program, args, { maxBuffer: 1 << 24 }, (e, out, err) => { if (e) { e.message = `${program}: ${e.message}\n${err}`.slice(0, 2000); fail(e); } else done(out); }));

/** The new package in the place of the running one. Gives the program to start then, or '' when the installer does that. */
const PUT = {
  async win32({ file }) {
    // It waits until the app is gone, and opens it again.
    await new Promise((done, fail) => { const child = spawn(file, ['--updated', '/S', '--force-run'], { detached: true, stdio: 'ignore' }); child.on('error', fail); child.on('spawn', () => { child.unref(); done(); }); });
    return '';
  },
  async linux({ file, program, appimage }) {
    if (appimage) {
      const fresh = `${appimage}.new`;
      fs.copyFileSync(file, fresh); fs.chmodSync(fresh, 0o755); fs.renameSync(fresh, appimage);
      return appimage;
    }
    // Ubuntu asks for the password in a window of its own.
    await run('pkexec', ['apt-get', 'install', '-y', '--reinstall', file]);
    return program;
  },
  async darwin({ file, program, folder }) {
    const app = program.slice(0, program.indexOf('.app/') + 4), at = path.join(folder, 'disk'), fresh = `${app}.new`, old = path.join(folder, 'old.app');
    if (app.startsWith('/Volumes/') || app.includes('/AppTranslocation/')) throw new Error('the app is not in a folder of its own');
    fs.mkdirSync(at, { recursive: true });
    await run('hdiutil', ['attach', '-nobrowse', '-readonly', '-mountpoint', at, file]);
    try {
      fs.rmSync(fresh, { recursive: true, force: true });
      await run('ditto', [path.join(at, 'nightskill.app'), fresh]);
    } finally { await run('hdiutil', ['detach', '-force', at]).catch(() => {}); }
    await run('codesign', ['--verify', '--deep', fresh]);
    fs.rmSync(old, { recursive: true, force: true });
    fs.renameSync(app, old);
    try { fs.renameSync(fresh, app); } catch (e) { fs.renameSync(old, app); throw e; }
    return program;
  },
};

class Update {
  /** `busy`: whether a flow runs now. `leave`: closes the app and starts the given program. `open`: gives the file to the person, when the app cannot do it itself. */
  constructor({ version, feed, files = FILES, folder, fetch, tell, busy, leave, open, log = () => {}, system, put = PUT, pause = 3000 }) {
    Object.assign(this, { version, feed, files, folder, fetch, tell, busy, leave, open, log, system, put, pause, newest: null });
    this.now = { state: 'none', version: '' };
    try { fs.rmSync(folder, { recursive: true, force: true }); } catch { /* the installer that brought this version may still close */ }
  }

  set(state, more = {}) { this.now = { state, version: this.newest?.version || '', ...more }; this.tell({ event: 'update', ...this.now }); return this.now; }

  /** Asks the site. It sends nothing about this computer. */
  async look() {
    if (!['none', 'there', 'failed'].includes(this.now.state)) return this.now;
    const said = await this.fetch(this.feed, { cache: 'no-cache', signal: AbortSignal.timeout(10_000) });
    if (!said.ok) throw new Error(`the site said ${said.status}`);
    const { version, files } = await said.json(), name = newer(version, this.version) && fileFor(version, this.system), file = name && files?.[name];
    if (!file || !/^[0-9a-f]{64}$/.test(file.sha256) || !(file.size > 0)) return this.now;
    this.newest = { version, name, size: file.size, sha256: file.sha256 };
    return this.now.state === 'none' || this.now.version !== version ? this.set('there') : this.now;
  }

  async start() {
    if (!this.newest || !['there', 'failed'].includes(this.now.state)) return;
    let file = '';
    try {
      this.set('getting', { part: 0 });
      file = await this.get();
      while (await this.busy()) { if (this.now.state !== 'waiting') this.set('waiting'); await new Promise(done => setTimeout(done, this.pause)); }
      this.set('putting');
      const program = await this.put[this.system.platform]({ file, folder: this.folder, ...this.system });
      await this.leave(program);
    } catch (e) {
      this.log(`update: ${e.message || e}`);
      // Nobody typed the password: nothing is wrong, and the package is here already.
      if (e.code === 126) return this.set('there');
      // Here, but the computer does not let the app do it: the person can.
      if (file && this.system.platform !== 'win32') { try { await this.open(file); return this.set('hand'); } catch (x) { this.log(`update: ${x}`); } }
      this.set('failed');
    }
  }

  async get() {
    const { version, name, size, sha256 } = this.newest, file = path.join(this.folder, name);
    fs.mkdirSync(this.folder, { recursive: true, mode: 0o700 });
    if (fs.existsSync(file)) {
      const hash = createHash('sha256');
      for await (const piece of fs.createReadStream(file)) hash.update(piece);
      if (hash.digest('hex') === sha256) return file;
    }
    const stop = new AbortController(), hash = createHash('sha256'), half = await fs.promises.open(`${file}.part`, 'w', 0o600);
    let late, got = 0, told = 0;
    const alive = () => { clearTimeout(late); late = setTimeout(() => stop.abort(new Error('nothing came any more')), STALLED); };
    try {
      alive();
      const said = await this.fetch(`${this.files}/app-v${version}/${name}`, { signal: stop.signal });
      if (!said.ok) throw new Error(`the file said ${said.status}`);
      for await (const piece of said.body) {
        alive();
        got += piece.length;
        if (got > size) throw new Error('the file is too long');
        hash.update(piece);
        await half.write(piece);
        const part = Math.floor(got / size * 100);
        if (part > told) this.set('getting', { part: told = part });
      }
    } finally { clearTimeout(late); await half.close(); }
    if (hash.digest('hex') !== sha256) throw new Error('this is not the file that the site promised');
    fs.renameSync(`${file}.part`, file);
    return file;
  }
}
module.exports = { Update, newer, fileFor };
