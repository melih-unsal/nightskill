// The extension against a stand-in for VS Code and a nightskill command that answers from a file.
const test = require('node:test'), assert = require('node:assert'), fs = require('fs'), os = require('os'), path = require('path'), Module = require('module')
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'ns-vscode-')), asked = path.join(dir, 'asked'), answer = path.join(dir, 'answer')
const command = path.join(dir, 'nightskill'); fs.writeFileSync(command, `#!/bin/sh\necho "$@" >> ${asked}\ncat ${answer}\n`, { mode: 0o755 })
const made = { commands: {}, sent: [], errors: [], hear: null, bar: { show() {}, dispose() {} }, name: command }
const vscode = {
  StatusBarAlignment: { Right: 2 }, ViewColumn: { Active: -1 }, ProgressLocation: { Notification: 15 },
  workspace: { getConfiguration: () => ({ get: () => made.name }) },
  commands: { registerCommand: (n, f) => (made.commands[n] = f, { dispose() {} }), executeCommand() {} },
  window: {
    createStatusBarItem: () => made.bar, withProgress: (_, f) => f(), showErrorMessage: async m => { made.errors.push(m) },
    createWebviewPanel: () => ({ reveal() {}, onDidDispose: f => { made.close = f }, webview: { set html(x) { made.html = x }, onDidReceiveMessage: f => { made.hear = f }, postMessage: m => made.sent.push(m) } }),
  },
}
const load = Module._load; Module._load = (n, ...more) => n === 'vscode' ? vscode : load(n, ...more)
const ext = require('./extension.js'), setup = require('./setup.js')
const context = (name, kept = {}) => ({ subscriptions: [], kept, globalStorageUri: { fsPath: path.join(dir, name) }, extension: { packageJSON: { version: '9.9.9' } },
  globalState: { get: k => kept[k], update: async (k, v) => { kept[k] = v } } })
const script = (file, text) => { fs.mkdirSync(path.dirname(file), { recursive: true }); fs.writeFileSync(file, `#!/bin/sh\n${text}\n`, { mode: 0o755 }); return file }
// A computer without nightskill and uv: nothing but the system on the PATH, and a home of its own.
const clean = name => { process.env.HOME = process.env.USERPROFILE = path.join(dir, name); fs.mkdirSync(process.env.HOME, { recursive: true }); process.env.PATH = process.platform === 'win32' ? `${process.env.SystemRoot}\\System32` : '/usr/bin:/bin'; for (const k of Object.keys(process.env)) if (/^(UV_TOOL|UV_PYTHON|XDG)/.test(k)) delete process.env[k] }
const status = { on: true, not_sent: 2_200_000, before: 23638, after: 12691, waiting: 0, sessions: [], projects: [], away: { tools: [], skills: [] } }
const until = async f => { for (let n = 0; n < 100 && !f(); n++) await new Promise(d => setTimeout(d, 20)); assert.ok(f()) }

test('the status bar says what was not sent, and the page gets the numbers', { skip: process.platform === 'win32' }, async () => {
  fs.writeFileSync(answer, JSON.stringify(status))
  const here = context('one'); void ext.activate(here)
  await until(() => made.bar.text === '$(rocket) 2.2M tokens not sent')
  made.commands['nightskill.open'](); await made.hear({ what: 'status' })
  assert.deepEqual(made.sent.at(-1), status)
  assert.match(made.html, /Content-Security-Policy/); assert.equal(made.html.match(/<script/g).length, 1)
  await made.hear({ what: 'forget', project: '/p', note: 'a "b" $(c)' })
  assert.match(fs.readFileSync(asked, 'utf8'), /copilot forget --project \/p --note a "b" \$\(c\)/)
  await made.hear({ what: 'rm -rf' }); assert.doesNotMatch(fs.readFileSync(asked, 'utf8'), /rm -rf/)
  made.name = path.join(dir, 'nothing'); await made.commands['nightskill.on']()
  assert.match(made.errors[0], /There is no .*nothing/)
  here.subscriptions.forEach(s => s.dispose()); made.close()
})
test('it says when it is off, and when it still learns', () => {
  assert.match(ext.words({ ...status, on: false })[0], /off/)
  assert.match(ext.words({ ...status, not_sent: 0, waiting: 4 })[1], /after 4 more sessions/)
  assert.match(ext.words(null)[1], /Click to start/)
})
test('without the command the page offers Set up, which installs it and leaves the rest to you', { skip: process.platform === 'win32' }, async () => {
  clean('bare'); made.name = 'nightskill'; made.sent.length = made.errors.length = 0
  const here = context('two'), bin = path.join(dir, 'tools'), log = path.join(dir, 'log')
  await ext.activate(here); assert.equal(made.sent.length, 0) // it says nothing until you click
  await made.commands['nightskill.on'](); assert.deepEqual(made.sent.at(-1), { setup: 'needed' })
  const uv = script(path.join(here.globalStorageUri.fsPath, 'uv'), 'echo "no space left" >&2; exit 1')
  await made.hear({ what: 'setup' }); assert.deepEqual(made.sent.at(-1), { setup: 'failed', text: 'no space left' })
  script(uv, `echo "$@" >> ${log}\n[ "$2" = dir ] && echo ${bin}; [ "$2" = install ] && { mkdir -p ${bin}; cp ${command} ${bin}/nightskill; }; exit 0`)
  fs.writeFileSync(answer, JSON.stringify({ ...status, on: false })); fs.writeFileSync(asked, '')
  await made.hear({ what: 'setup' })
  assert.ok(made.sent.some(s => s.setup === 'running')); assert.equal(made.sent.at(-1).on, false)
  assert.equal(here.kept.command, path.join(bin, 'nightskill')); assert.deepEqual(made.errors, [])
  assert.doesNotMatch(fs.readFileSync(asked, 'utf8'), /copilot on/)
  here.subscriptions.forEach(s => s.dispose()); made.close()
  const later = context('two', here.kept); await ext.activate(later) // the extension is newer now
  assert.match(fs.readFileSync(log, 'utf8'), /^tool upgrade nightskill$/m); later.subscriptions.forEach(s => s.dispose())
})
test('a file that is not the expected one is not used', async () => {
  const server = require('http').createServer((q, a) => a.end('something else')).listen(0, '127.0.0.1'); await new Promise(d => server.once('listening', d))
  const to = path.join(dir, 'other')
  await assert.rejects(setup.download(to, ['uv.tar.gz', '0'.repeat(64)], `http://127.0.0.1:${server.address().port}/`), /not the file that was expected/)
  assert.equal(fs.existsSync(to), false); server.close()
})
// NIGHTSKILL_REAL=1: downloads uv and installs nightskill from PyPI, as on a computer that has neither.
test('Set up works for real', { skip: !process.env.NIGHTSKILL_REAL, timeout: 600000 }, async () => {
  clean('real'); made.name = 'nightskill'; made.sent.length = made.errors.length = 0
  const here = context('three'); await ext.activate(here)
  made.commands['nightskill.open'](); await made.hear({ what: 'setup' })
  assert.equal(made.sent.at(-1).on, false, JSON.stringify(made.sent.at(-1))); assert.deepEqual(made.errors, [])
  assert.ok(made.sent.some(s => /Downloading uv/.test(s.text))); assert.ok(here.kept.command.startsWith(process.env.HOME))
  await made.hear({ what: 'on' }); assert.equal(made.sent.at(-1).on, true, JSON.stringify(made.errors))
  await made.commands['nightskill.off'](); assert.equal(made.sent.at(-1).on, false)
  here.subscriptions.forEach(s => s.dispose())
})
