// What the window may ask for. Most questions go to the engine as they are. The key never goes back to the window.
const fail = (problem, error = '') => ({ ok: false, problem, error });

function answers({ engine, keep }) {
  const waiting = { signin: null };
  return {
    async ask(question) {
      if (!question || typeof question !== 'object' || typeof question.do !== 'string') return fail('other', 'no question');
      const { id: _, key, ...asked } = question;
      if (asked.do === 'key.save') {
        const said = await engine.ask({ do: 'key.check', key: String(key || '') });
        if (said.ok) keep.setKey(String(key), said.data.provider, said.data.model);
        return said;
      }
      if (asked.do === 'say') {
        const mine = keep.key();
        if (!mine) return fail('wrong_key');
        return engine.ask({ ...asked, key: mine, provider: keep.now.provider, model: keep.now.model });
      }
      // A guess that needs a key: without one there is none, and that is no problem.
      if (['table.guess', 'repair.find'].includes(asked.do)) {
        const mine = keep.key();
        return mine ? engine.ask({ ...asked, key: mine, provider: keep.now.provider, model: keep.now.model }) : { ok: true, data: {} };
      }
      if (asked.do === 'site.signin') return this.signIn(String(asked.site || ''));
      return engine.ask(asked);
    },
    heard(event) {
      if (event.event === 'record' && event.signin && ['done', 'closed'].includes(event.status)) waiting.signin?.(event.status);
    },
    /** Opens the site, waits until the person says that they are in, and keeps that session. */
    async signIn(site) {
      const ended = new Promise(resolve => { waiting.signin = resolve; });
      const began = await engine.ask({ do: 'record.start', url: site, signin: true, language: keep.now.lang || 'en' });
      if (!began.ok) return began;
      const how = await ended;
      waiting.signin = null;
      if (how === 'closed') { await engine.ask({ do: 'record.cancel' }); return fail('login'); }
      const said = await engine.ask({ do: 'record.stop' });
      return said.ok ? { ok: true, data: said.data.signed_in } : said;
    },
  };
}
module.exports = { answers };
