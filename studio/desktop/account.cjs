// Signing in happens in the person's own browser, on the web page of the app, and comes back here: to this computer only, once, and only with the
// secret that this app made up a moment ago.
const http = require('node:http');
const { randomBytes, timingSafeEqual } = require('node:crypto');

const same = (a, b) => { const x = Buffer.from(String(a)), y = Buffer.from(String(b)); return x.length === y.length && timingSafeEqual(x, y); };

function signIn({ site, open, wait = 5 * 60_000 }) {
  const state = randomBytes(24).toString('base64url'), from = new URL(site).origin;
  return new Promise((resolve, reject) => {
    const server = http.createServer((request, response) => {
      const port = server.address().port, head = { 'access-control-allow-origin': from, 'access-control-allow-headers': 'content-type', 'access-control-allow-private-network': 'true', vary: 'origin' };
      const answer = (code, text = '') => { response.writeHead(code, head); response.end(text); };
      if (request.headers.host !== `127.0.0.1:${port}` || request.headers.origin !== from) return answer(403);
      if (request.method === 'OPTIONS') return answer(204);
      if (request.method !== 'POST' || request.url !== '/signed-in') return answer(404);
      let body = '';
      request.on('data', part => { body += part; if (body.length > 20_000) request.destroy(); });
      request.on('end', () => {
        let said;
        try { said = JSON.parse(body); } catch { return answer(400); }
        if (!same(said.state, state) || typeof said.token !== 'string' || !said.token) return answer(403);
        response.writeHead(200, head);
        response.end('ok', () => end(() => resolve(said.token)));  // the answer is out before the connections close
      });
    });
    const late = setTimeout(() => end(() => reject(new Error('nobody signed in'))), wait);
    const end = then => { clearTimeout(late); server.close(); server.closeAllConnections?.(); then(); };
    server.on('error', e => end(() => reject(e)));
    server.listen(0, '127.0.0.1', () => open(`${from}/#/connect/${server.address().port}/${state}`));
  });
}
module.exports = { signIn };
