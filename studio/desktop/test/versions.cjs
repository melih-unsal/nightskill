// A site with a new version, for the tests: what nightskill.web.app/app.json and the releases are for people.
const { createHash } = require('node:crypto');
const http = require('node:http');

async function site(content, { version, name }) {
  const promise = { size: content.length, sha256: createHash('sha256').update(content).digest('hex') };
  const it = { asked: [], promise, feed: { version, files: { [name]: promise } } };
  const server = http.createServer((q, r) => {
    it.asked.push(q.url);
    if (q.url === '/app.json') return r.end(JSON.stringify(it.feed));
    if (q.url === `/app-v${version}/${name}`) return r.end(content);
    r.statusCode = 404; r.end();
  });
  await new Promise(done => server.listen(0, '127.0.0.1', done));
  return Object.assign(it, { at: `http://127.0.0.1:${server.address().port}`, close: () => new Promise(done => { server.close(done); server.closeAllConnections(); }) });
}
module.exports = { site };
