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
    createWebviewPanel: () => ({ reveal() {}, onDidDispose() {}, webview: { set html(x) { made.html = x }, onDidReceiveMessage: f => { made.hear = f }, postMessage: m => made.sent.push(m) } }),
  },
}
const load = Module._load; Module._load = (n, ...more) => n === 'vscode' ? vscode : load(n, ...more)
const ext = require('./extension.js')
const status = { on: true, not_sent: 2_200_000, before: 23638, after: 12691, waiting: 0, sessions: [], projects: [], away: { tools: [], skills: [] } }
const until = async f => { for (let n = 0; n < 100 && !f(); n++) await new Promise(d => setTimeout(d, 20)); assert.ok(f()) }

test('the status bar says what was not sent, and the page gets the numbers', { skip: process.platform === 'win32' }, async () => {
  fs.writeFileSync(answer, JSON.stringify(status))
  const context = { subscriptions: [] }; ext.activate(context)
  await until(() => made.bar.text === '$(rocket) 2.2M tokens not sent')
  made.commands['nightskill.open'](); await made.hear({ what: 'status' })
  assert.deepEqual(made.sent.at(-1), status)
  assert.match(made.html, /Content-Security-Policy/); assert.equal(made.html.match(/<script/g).length, 1)
  await made.hear({ what: 'forget', project: '/p', note: 'a "b" $(c)' })
  assert.match(fs.readFileSync(asked, 'utf8'), /copilot forget --project \/p --note a "b" \$\(c\)/)
  await made.hear({ what: 'rm -rf' }); assert.doesNotMatch(fs.readFileSync(asked, 'utf8'), /rm -rf/)
  made.name = path.join(dir, 'nothing'); await made.commands['nightskill.on']()
  assert.match(made.errors[0], /was not found/)
  context.subscriptions.forEach(s => s.dispose())
})
test('it says when it is off, and when it still learns', () => {
  assert.match(ext.words({ ...status, on: false })[0], /off/)
  assert.match(ext.words({ ...status, not_sent: 0, waiting: 4 })[1], /after 4 more sessions/)
  assert.match(ext.words(null)[1], /Click to start/)
})
