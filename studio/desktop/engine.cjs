// The engine as a child process: one line of JSON for each question, answer and event.
const { spawn } = require('node:child_process');
const { existsSync } = require('node:fs');
const path = require('node:path');

/** Where the engine is: in the packed app, in studio/desktop/engine after engine.py, or in a Python with nightskill in it. */
function command(resources) {
  const name = process.platform === 'win32' ? 'nightskill-engine.exe' : 'nightskill-engine';
  for (const at of [resources && path.join(resources, 'engine', name), path.join(__dirname, 'engine', 'nightskill-engine', name)]) if (at && existsSync(at)) return [at];
  return [process.env.NIGHTSKILL_PYTHON || 'python3', '-m', 'nightskill.studio'];
}

class Engine {
  constructor(start, { env = {}, tell = () => {}, log = () => {} } = {}) {
    Object.assign(this, { start, env, tell, log, open: new Map(), next: 1, ended: false, starts: [] });
    this.run();
  }

  run() {
    const [program, ...args] = this.start;
    const child = this.child = spawn(program, [...args, 'serve'], { env: { ...process.env, ...this.env }, stdio: ['pipe', 'pipe', 'pipe'], windowsHide: true });
    let rest = '';
    child.stdout.setEncoding('utf8');
    child.stdout.on('data', text => {
      const lines = (rest + text).split('\n');
      rest = lines.pop();
      for (const line of lines) if (line.trim()) this.heard(line);
    });
    child.stderr.setEncoding('utf8');
    child.stderr.on('data', text => this.log(text));
    child.stdin.on('error', () => { /* it ended: `exit` says so */ });
    child.on('error', e => { this.log(String(e)); this.gone(child, e.code); });
    child.on('exit', code => this.gone(child, code));
  }

  heard(line) {
    let said;
    try { said = JSON.parse(line); } catch { return this.log(line); }
    if (said.id === undefined || !this.open.has(said.id)) return this.tell(said);
    const answer = this.open.get(said.id);
    this.open.delete(said.id);
    answer(said);
  }

  /** It ended by itself: whoever waits hears it, and it starts again, but not forever. */
  gone(child, code) {
    if (this.child !== child) return;
    this.child = null;
    for (const answer of this.open.values()) answer({ ok: false, problem: 'other', error: `the engine ended (${code})` });
    this.open.clear();
    if (this.ended) return;
    const now = Date.now();
    this.starts = [...this.starts.filter(t => now - t < 60_000), now];
    if (this.starts.length <= 3) setTimeout(() => { if (!this.ended) { this.run(); this.tell({ event: 'flows' }); } }, 500);
    else this.tell({ event: 'problem', text: 'the engine does not start' });
  }

  ask(question) {
    if (!this.child) return Promise.resolve({ ok: false, problem: 'other', error: 'the engine is not running' });
    const id = this.next++;
    return new Promise(done => { this.open.set(id, done); this.child.stdin.write(JSON.stringify({ ...question, id }) + '\n'); });
  }

  /** Closing its input ends it: it closes its browsers first. */
  async end() {
    this.ended = true;
    const child = this.child;
    if (!child) return;
    const done = new Promise(resolve => child.once('exit', resolve));
    child.stdin.end();
    const late = setTimeout(() => child.kill(), 5000);
    await done;
    clearTimeout(late);
  }
}
module.exports = { Engine, command };
