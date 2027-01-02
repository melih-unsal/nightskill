// Shows what the copilot of nightskill saved: in the status bar, and on a page. All of it comes from the nightskill command.
const vscode = require('vscode')
const { execFile } = require('child_process')
const { randomBytes } = require('crypto')
const { readFileSync } = require('fs')
const path = require('path')
const setup = require('./setup')

let bar, panel, context, stage // stage: what Set up says on the page while the command is missing or being installed

const short = n => n >= 1e9 ? `${(n / 1e9).toFixed(1)}B` : n >= 1e6 ? `${(n / 1e6).toFixed(1)}M` : n >= 1e4 ? `${Math.round(n / 1e3)}K` : String(n)

function run(...args) {
  const name = vscode.workspace.getConfiguration('nightskill').get('command') || 'nightskill', yours = path.basename(name) !== name
  const file = yours ? name : setup.find(name, path.dirname(context.globalState.get('command') || ''))
  if (!file) return Promise.reject(Object.assign(new Error('The nightskill command is not there yet.'), { missing: true }))
  return new Promise((done, failed) => execFile(file, ['copilot', ...args], { timeout: 180000, maxBuffer: 64 << 20, windowsHide: true, env: { ...process.env, PYTHONIOENCODING: 'utf-8' } }, (e, out, err) => {
    if (!e) return done(out)
    failed(new Error(e.code === 'ENOENT' ? `There is no ${file}. Look at the setting nightskill.command.` : String(err || out || e.message).trim().slice(0, 300)))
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
  if (stage && stage.setup === 'running') return tell(stage)
  let s = null
  try { s = JSON.parse(await run('status', '--json')); stage = null } catch (e) { if (panel || !e.missing) void problem(e) }
  const [text, tip] = words(s)
  bar.text = text; bar.tooltip = tip
  if (s) tell(s)
}

function tell(s) { if (panel) void panel.webview.postMessage(s) }

async function problem(e) {
  if (e.missing) { stage = stage || { setup: 'needed' }; open(); return tell(stage) }
  await vscode.window.showErrorMessage(`nightskill: ${e.message}`)
}

// Only when you press Set up. The settings of your agents stay as they are until you turn the copilot on.
async function prepare() {
  if (stage && stage.setup === 'running') return
  const say = text => tell(stage = { setup: 'running', text })
  say('Starting')
  try {
    await context.globalState.update('command', await setup.install(context.globalStorageUri.fsPath, say))
    stage = null
  } catch (e) { return tell(stage = { setup: 'failed', text: e.message }) }
  await refresh()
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
  panel.webview.onDidReceiveMessage(q => q.what === 'status' ? refresh() : q.what === 'setup' ? prepare() : ['on', 'ahead', 'no-ahead'].includes(q.what) ? act(q.what) : q.what === 'forget' ? act('forget', '--project', q.project, '--note', q.note) : undefined)
  panel.webview.html = page()
}

function activate(here) {
  context = here
  bar = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right, 90)
  bar.command = 'nightskill.open'; [bar.text, bar.tooltip] = words(null); bar.show()
  const timer = setInterval(refresh, 120000)
  context.subscriptions.push(bar, { dispose: () => clearInterval(timer) },
    vscode.commands.registerCommand('nightskill.open', open), vscode.commands.registerCommand('nightskill.on', () => act('on')), vscode.commands.registerCommand('nightskill.off', () => act('off')))
  const ours = context.globalState.get('command')
  return (ours ? setup.update(context.globalStorageUri.fsPath, ours, context.extension.packageJSON.version).catch(() => {}) : Promise.resolve()).then(refresh)
}

module.exports = { activate, deactivate() {}, words, page }
