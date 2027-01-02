// Finds the nightskill command, and installs it when you press Set up: with the uv of your computer, or with one that is downloaded for it.
const { execFile } = require('child_process')
const { createHash } = require('crypto')
const fs = require('fs')
const os = require('os')
const path = require('path')

// A release of uv by its makers, and the SHA-256 of each file. A file with another one is not used.
const UV = 'https://github.com/astral-sh/uv/releases/download/0.14.0/'
const FILES = {
  'linux-x64': ['uv-x86_64-unknown-linux-musl.tar.gz', 'faea6f7a44be208b108a0356a889cad02491e558920276c8622cf8c9d2caca08'],
  'linux-arm64': ['uv-aarch64-unknown-linux-musl.tar.gz', 'b2e6fd5c9810c7a510850c23d53b673c46c38cbdf88c20c20a4e2f2fcc6c699c'],
  'darwin-x64': ['uv-x86_64-apple-darwin.tar.gz', '07fdb9ee2c47f75a690aa112499a47795d16f4d4c6003e1fb039d129a7f75f45'],
  'darwin-arm64': ['uv-aarch64-apple-darwin.tar.gz', '9f29a3f22aff771cb5695eb5e3f77e359177e6d09ea0278b0aa3928ec6b63fb1'],
  'win32-x64': ['uv-x86_64-pc-windows-msvc.zip', '4599e5fcab7f4eb1c1524c2ead0a95f825971b5d32015cdc22477193b4b7e27f'],
  'win32-arm64': ['uv-aarch64-pc-windows-msvc.zip', '8499027486706f43a068b484e8ff22cc2eafe84d9207da46de848832544ff404'],
}
const exe = name => process.platform === 'win32' ? name + '.exe' : name

// The full path of a command: on the PATH, or where installers put it. An editor that was not started from a terminal often has a short PATH.
function find(name, ...more) {
  const home = os.homedir(), places = [...more, ...(process.env.PATH || '').split(path.delimiter), path.join(home, '.local', 'bin'), path.join(home, '.cargo', 'bin'), ...(process.platform === 'win32' ? [] : ['/opt/homebrew/bin', '/usr/local/bin'])]
  return places.filter(path.isAbsolute).map(dir => path.join(dir, exe(name))).find(file => { try { fs.accessSync(file, fs.constants.X_OK); return fs.statSync(file).isFile() } catch { return false } })
}

const call = (file, args) => new Promise((done, failed) => execFile(file, args, { timeout: 900000, maxBuffer: 16 << 20, windowsHide: true, env: { ...process.env, UV_NO_PROGRESS: '1' } }, (e, out, err) => e ? failed(new Error(String(err || e.message).trim().slice(-400))) : done(String(out).trim())))

async function download(dir, [file, sha256], from = UV) {
  const answer = await fetch(from + file).catch(e => { throw new Error(`${new URL(from).host} could not be reached: ${(e.cause && e.cause.message) || e.message}`) })
  if (!answer.ok) throw new Error(`${new URL(from).host} answered ${answer.status} for ${file}`)
  const got = Buffer.from(await answer.arrayBuffer())
  if (createHash('sha256').update(got).digest('hex') !== sha256) throw new Error(`${file} is not the file that was expected, so it was not used`)
  fs.mkdirSync(dir, { recursive: true })
  const packed = path.join(dir, file)
  fs.writeFileSync(packed, got)
  try { // The tar of Windows opens zip files too. Another tar on the PATH may not.
    await call(process.platform === 'win32' ? path.join(process.env.SystemRoot || 'C:\\Windows', 'System32', 'tar.exe') : 'tar', ['-xf', packed, '-C', dir, ...(file.endsWith('.zip') ? [] : ['--strip-components=1'])])
  } finally { fs.rmSync(packed, { force: true }) }
  return path.join(dir, exe('uv'))
}

// Installs nightskill for this user and gives the full path of its command. `say` is told what happens meanwhile.
async function install(dir, say) {
  let uv = find('uv', dir)
  if (!uv) {
    const file = FILES[`${process.platform}-${process.arch}`]
    if (!file) throw new Error('There is no uv for this computer. Install nightskill with pipx: pipx install nightskill')
    say('Downloading uv, which installs nightskill')
    uv = await download(dir, file)
  }
  say('Installing nightskill')
  await call(uv, ['tool', 'install', 'nightskill'])
  return path.join(await call(uv, ['tool', 'dir', '--bin']), exe('nightskill'))
}

// What Set up installed keeps the version of the extension, which your editor keeps up to date.
async function update(dir, command, version) {
  const uv = find('uv', dir)
  if (uv && await call(command, ['--version']) !== version) await call(uv, ['tool', 'upgrade', 'nightskill'])
}

module.exports = { find, install, update, download }
