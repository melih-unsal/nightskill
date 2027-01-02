// Shows what the copilot of nightskill saved: in the status bar, and on a page. All of it comes from the nightskill command.
const vscode = require('vscode')
const { execFile } = require('child_process')
const { randomBytes } = require('crypto')
const { readFileSync } = require('fs')
const path = require('path')

const INSTALL = 'uv tool install nightskill'
let bar, panel

const short = n => n >= 1e9 ? `${(n / 1e9).toFixed(1)}B` : n >= 1e6 ? `${(n / 1e6).toFixed(1)}M` : n >= 1e4 ? `${Math.round(n / 1e3)}K` : String(n)

function run(...args) {
  const name = vscode.workspace.getConfiguration('nightskill').get('command') || 'nightskill'
  return new Promise((done, failed) => execFile(name, ['copilot', ...args], { timeout: 180000, maxBuffer: 64 << 20, windowsHide: true, env: { ...process.env, PYTHONIOENCODING: 'utf-8' } }, (e, out, err) => {
    if (!e) return done(out)
    failed(Object.assign(new Error(e.code === 'ENOENT' ? 'The nightskill command was not found.' : String(err || out || e.message).trim().slice(0, 300)), { missing: e.code === 'ENOENT' }))
  }))
}

// What the status bar says, from the answer of `nightskill copilot status --json`.
function words(s) {
  if (!s) return ['$(rocket) nightskill', 'Lowers the tokens of Claude Code, Codex, Gemini CLI, Cursor and OpenClaw. Click to start.']
  if (!s.on) return ['$(rocket) nightskill off', 'The copilot is off. Click to turn it on.']
  if (s.not_sent) return [`$(rocket) ${short(s.not_sent)} tokens not sent`, `nightskill: ${short(s.after)} tokens go with every step of Claude Code, ${short(s.before)} before.`]
  return [s.waiting ? '$(rocket) nightskill learns' : '$(rocket) nightskill', s.waiting ? `Tools that you never use are put away after ${s.waiting} more sessions of Claude Code.` : 'Work as always.']
}

async function refresh() {
  let s = null
  try { s = JSON.parse(await run('status', '--json')) } catch (e) { if (panel) void problem(e) }
  const [text, tip] = words(s)
  bar.text = text; bar.tooltip = tip
  if (panel && s) void panel.webview.postMessage(s)
  return s
}

async function problem(e) {
  const pick = await vscode.window.showErrorMessage(`nightskill: ${e.message}`, ...(e.missing ? ['Install', 'Set the path'] : []))
  if (pick === 'Install') { const t = vscode.window.createTerminal('nightskill'); t.show(); t.sendText(INSTALL, false) } // you press Enter yourself
  if (pick === 'Set the path') void vscode.commands.executeCommand('workbench.action.openSettings', 'nightskill.command')
}

async function act(...args) {
  try { await vscode.window.withProgress({ location: vscode.ProgressLocation.Notification, title: 'nightskill' }, () => run(...args)) } catch (e) { void problem(e) }
  await refresh()
}

function page() {
  const nonce = randomBytes(16).toString('base64')
  return readFileSync(path.join(__dirname, 'copilot.html'), 'utf8')
    .replace('<meta charset="utf-8">', `<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-${nonce}'">`)
    .replace('<script>', `<script nonce="${nonce}">document.documentElement.dataset.theme = /vscode-(dark|high-contrast(?!-light))/.test(document.body.className) ? 'dark' : 'light'\n`)
}

function open() {
  if (panel) return panel.reveal()
  panel = vscode.window.createWebviewPanel('nightskill', 'nightskill copilot', vscode.ViewColumn.Active, { enableScripts: true, localResourceRoots: [] })
  panel.onDidDispose(() => { panel = undefined })
  panel.webview.onDidReceiveMessage(q => q.what === 'status' ? refresh() : ['on', 'ahead', 'no-ahead'].includes(q.what) ? act(q.what) : q.what === 'forget' ? act('forget', '--project', q.project, '--note', q.note) : undefined)
  panel.webview.html = page()
}

function activate(context) {
  bar = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right, 90)
  bar.command = 'nightskill.open'; [bar.text, bar.tooltip] = words(null); bar.show()
  const timer = setInterval(refresh, 120000)
  context.subscriptions.push(bar, { dispose: () => clearInterval(timer) },
    vscode.commands.registerCommand('nightskill.open', open), vscode.commands.registerCommand('nightskill.on', () => act('on')), vscode.commands.registerCommand('nightskill.off', () => act('off')))
  void refresh()
}

module.exports = { activate, deactivate() {}, words, page }
