// What the app keeps next to the flows. The key is only written when the operating system can lock it; without that it is kept until the app closes.
const fs = require('node:fs');
const path = require('node:path');

class Keep {
  constructor(folder, safe) {
    this.file = path.join(folder, 'app.json');
    this.safe = safe;
    this.inMemory = '';
    try { this.now = JSON.parse(fs.readFileSync(this.file, 'utf8')); } catch { this.now = {}; }
  }
  save(more) {
    this.now = { ...this.now, ...more };
    fs.mkdirSync(path.dirname(this.file), { recursive: true });
    const fresh = `${this.file}.new`;
    fs.writeFileSync(fresh, JSON.stringify(this.now, null, 2), { mode: 0o600 });
    fs.renameSync(fresh, this.file);
  }
  setKey(key, provider, model) {
    if (this.safe.isEncryptionAvailable()) { this.inMemory = ''; this.save({ key: this.safe.encryptString(key).toString('base64'), provider, model }); }
    else { this.inMemory = key; this.save({ key: '', provider, model }); }
  }
  key() {
    if (this.inMemory) return this.inMemory;
    if (!this.now.key) return '';
    try { return this.safe.decryptString(Buffer.from(this.now.key, 'base64')); } catch { return ''; }
  }
  forgetKey() { this.inMemory = ''; this.save({ key: '', provider: '', model: '' }); }
}
module.exports = { Keep };
