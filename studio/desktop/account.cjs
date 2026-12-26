// Signing in happens in the person's own browser, on the web page of the app, and comes back here: to this computer only, once, and only with the
// secret that this app made up a moment ago.
const http = require('node:http');
const { randomBytes, timingSafeEqual } = require('node:crypto');

const same = (a, b) => { const x = Buffer.from(String(a)), y = Buffer.from(String(b)); return x.length === y.length && timingSafeEqual(x, y); };

const page = lang => `<!doctype html><title>nightskill</title><body style="font:22px system-ui;display:grid;place-items:center;height:90vh;background:#2b2796;color:#fff;text-align:center"><p>${lang === 'tr' ? 'Oldu. Bu sekmeyi kapat\u0131p nightskill uygulamas\u0131na d\u00f6nebilirsin.' : 'Done. You can close this tab and go back to the nightskill app.'}`;

function signIn({ site, open, wait = 5 * 60_000 }) {
  const state = randomBytes(24).toString('base64url'), from = new URL(site).origin;
  return new Promise((resolve, reject) => {
    const server = http.createServer((request, response) => {
      const answer = (code, text = '', then) => { response.writeHead(code, { 'content-type': 'text/html; charset=utf-8', 'content-security-policy': "default-src 'none'; style-src 'unsafe-inline'", connection: 'close' }); response.end(text, then); };
      if (request.headers.host !== `127.0.0.1:${server.address().port}` || request.headers.origin !== from) return answer(403);
      if (request.method !== 'POST' || request.url !== '/signed-in') return answer(404);
      let body = '';
      request.on('data', part => { body += part; if (body.length > 20_000) request.destroy(); });
      request.on('end', () => {
        const said = new URLSearchParams(body), token = said.get('token');
        if (!same(said.get('state'), state) || !token) return answer(403);
        answer(200, page(said.get('lang')), () => end(() => resolve(token)));
      });
    });
    const late = setTimeout(() => end(() => reject(new Error('nobody signed in'))), wait);
    const end = then => { clearTimeout(late); server.close(); then(); };
    server.on('error', e => end(() => reject(e)));
    server.listen(0, '127.0.0.1', () => open(`${from}/#/connect/${server.address().port}/${state}`));
  });
}
module.exports = { signIn };
