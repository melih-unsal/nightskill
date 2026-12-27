// @vitest-environment node
// The account with the real rules: npm --prefix firebase test starts the emulators and runs this.
import { readFileSync } from 'node:fs';
import { assertFails, assertSucceeds, initializeTestEnvironment, type RulesTestEnvironment } from '@firebase/rules-unit-testing';
import { collection, deleteDoc, doc, getDoc, getDocs, serverTimestamp, setDoc, updateDoc, Timestamp } from 'firebase/firestore';
import { onLog } from 'firebase/app';
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it } from 'vitest';
import { bare, close, connect, removeAccount, shareComputer, webBridge, withToken, type Cloud, type Computer } from './cloud';
import { demoBridge } from './demo';
import { isOpen } from './computers';
import type { Bridge } from './types';

const PROJECT = 'demo-nightskill', every = it;
let env: RulesTestEnvironment;
beforeAll(async () => { env = await initializeTestEnvironment({ projectId: PROJECT, firestore: { host: '127.0.0.1', port: 8085, rules: readFileSync(`${__dirname}/../firebase/firestore.rules`, 'utf8') } }); });
afterAll(() => env.cleanup());
beforeEach(() => env.clearFirestore());

const computer = (more = {}) => ({ name: 'PC', version: '1', seen: serverTimestamp(), open: true, flows: '[]', runs: '[]', schedules: '[]', ...more });
const order = (more = {}) => ({ computer: 'pc', do: 'run', flow: 'a', given: '{}', at: serverTimestamp(), status: 'new', ...more });

describe('the rules', () => {
  it('let nobody see or change what is of somebody else', async () => {
    const ada = env.authenticatedContext('ada').firestore() as any, bo = env.authenticatedContext('bo').firestore() as any, nobody = env.unauthenticatedContext().firestore() as any;
    await assertSucceeds(setDoc(doc(ada, 'users/ada/computers/pc'), computer()));
    await assertSucceeds(setDoc(doc(ada, 'users/ada/orders/o'), order()));
    for (const db of [bo, nobody]) {
      await assertFails(getDoc(doc(db, 'users/ada/computers/pc')));
      await assertFails(getDocs(collection(db, 'users/ada/orders')));
      await assertFails(setDoc(doc(db, 'users/ada/orders/x'), order()));
      await assertFails(updateDoc(doc(db, 'users/ada/orders/o'), { status: 'taken' }));
      await assertFails(deleteDoc(doc(db, 'users/ada/computers/pc')));
    }
    await assertFails(setDoc(doc(ada, 'other/x'), { a: 1 }));
    await assertFails(setDoc(doc(ada, 'users/ada'), { a: 1 }));
  });
  it('take only what belongs in a document', async () => {
    const ada = env.authenticatedContext('ada').firestore() as any, at = (path: string) => doc(ada, `users/ada/${path}`);
    for (const wrong of [{ extra: 1 }, { seen: Timestamp.fromMillis(0) }, { flows: 'x'.repeat(900_001) }, { name: 5 }, { name: 'x'.repeat(81) }, { auto: 'yes' }]) await assertFails(setDoc(at('computers/pc'), computer(wrong)));
    for (const wrong of [{ do: 'record.start' }, { status: 'ended' }, { at: Timestamp.fromMillis(0) }, { given: 'x'.repeat(20_000) }, { by: 'you' }]) await assertFails(setDoc(at('orders/o'), order(wrong)));
    await setDoc(at('orders/o'), order());
    await assertFails(updateDoc(at('orders/o'), { flow: 'b' }));
    await assertFails(updateDoc(at('orders/o'), { status: 'new', given: '1' }));
    await assertSucceeds(updateDoc(at('orders/o'), { status: 'taken' }));
    await assertSucceeds(updateDoc(at('orders/o'), { status: 'ended', result: 'true' }));
  });
});

describe('a computer and the web', () => {
  // About one time in four the emulator breaks one of its own answers ("Received message larger than max", with any client and any
  // Node), and the SDK then waits a minute. Only that starts a test again, and nothing else does.
  let broken = () => {}, ada = 0;
  onLog(({ message }) => { if (/Received message larger than max/.test(message)) broken(); }, { level: 'debug' });
  const it = (name: string, test: () => void | Promise<void>) => every(name, async () => {
    for (let left = 5; ; left--) {
      let hurt = false;
      const lost = new Promise<never>((_, no) => { broken = () => { hurt = true; no(new Error('the emulator broke an answer')); }; });
      try { return await Promise.race([test(), lost]); } catch (e) { if (!hurt || !left) throw e; }
      open.splice(0);
      ada += 1; // somebody new, so that nothing of the broken try is in the way
    }
  }, 40_000);
  const clouds: Cloud[] = [];
  const person = async (name: string, who = `ada${ada}`) => {
    const cloud = connect({ apiKey: 'x', projectId: PROJECT, authDomain: 'x' }, 'test', `${name}-${clouds.length}`);
    clouds.push(cloud);
    await withToken(cloud, JSON.stringify({ sub: who, email: `${who}@example.com`, email_verified: true }));
    return cloud;
  };
  const until = async (is: () => unknown) => { const late = Date.now() + 8000; while (!(await is())) { if (Date.now() > late) throw new Error('it did not happen'); await new Promise(done => setTimeout(done, 30)); } };
  const open: (() => Promise<void>)[] = [];
  afterEach(async () => { for (const end of open.splice(0)) await end(); });
  afterAll(async () => { for (const c of clouds) await close(c).catch(() => {}); });

  const pair = async (answers = false, real: Bridge = demoBridge(.01)) => {
    const asked: any[] = [], bridge: Bridge = { ...real, ask: ((c: string, m: any) => { asked.push([c, m]); return real.ask(c, m); }) as any };
    const desk = await person('desk'), web = await person('web');
    const shared = shareComputer(desk, bridge, { id: 'pc', name: 'My computer', version: '1' }, () => answers, 30);
    await shared.first;
    let computers: Computer[] = [];
    const seen = webBridge(web, all => { computers = all; }, 3000);
    await seen.ask('flows');
    const end = async () => { seen.stop(); await shared.stop(); };
    open.push(end);
    return { asked, shared, seen, web, desk, computers: () => computers, end };
  };

  it('shows the flows without the values of the first time', async () => {
    const p = await pair(), flows = await p.seen.ask('flows');
    expect(flows.map((f: any) => f.name)).toEqual(['add-a-customer', 'euro-rate', 'request-leave']);
    const uid = p.web.auth.currentUser!.uid, text = JSON.stringify((await getDoc(doc(p.web.db, `users/${uid}/computers/pc`))).data());
    for (const secret of ['Ada Park', 'ada@example.com', '1.17', 'leads']) expect(text).not.toContain(secret);
    expect(isOpen(p.computers()[0])).toBe(true);
    await p.end();
    await until(async () => (await getDoc(doc(p.web.db, `users/${uid}/computers/pc`))).data()?.open === false);
  });

  it('runs a flow on the computer, and the order is gone after it', async () => {
    const p = await pair(), events: any[] = [];
    p.seen.on(e => events.push(e));
    const run = await p.seen.ask('run', { flow: 'add-a-customer', run: 'r', given: { name: 'Bo', email: 'b', company: 'c' } });
    expect([run.status, run.by, run.answer]).toEqual(['done', 'web', undefined]);
    expect(p.asked.find(a => a[0] === 'run')[1]).toEqual({ flow: 'add-a-customer', given: { name: 'Bo', email: 'b', company: 'c' }, by: 'web' });
    expect(events.filter(e => e.event === 'run').map(e => e.ended || false)).toEqual([false, true]);
    const uid = p.web.auth.currentUser!.uid;
    await until(async () => (await getDocs(collection(p.web.db, `users/${uid}/orders`))).empty);
    await until(() => p.computers()[0].runs.length === 4);
  });

  it('gives an answer only when the person wants it on the web', async () => {
    const p = await pair(true);
    expect((await p.seen.ask('run', { flow: 'euro-rate', run: 'r', given: {} })).answer).toBe('1.17');
  });

  it('renames and removes there, and does nothing else for the web', async () => {
    const p = await pair();
    await p.seen.ask('change', { flow: 'euro-rate', changes: [{ do: 'title', title: 'Kur' }] });
    expect(p.asked.some(a => a[0] === 'change' && a[1].changes[0].title === 'Kur')).toBe(true);
    await p.seen.ask('remove', { flow: 'request-leave' });
    expect(p.asked.some(a => a[0] === 'remove')).toBe(true);
    for (const no of ['record.start', 'say', 'logins', 'key.check', 'table.run']) await expect(p.seen.ask(no)).rejects.toThrow();
  });

  it('repairs a step on the computer, and gets no picture and no value of the page', async () => {
    const p = await pair(), given = { from: '2027-01-04', to: '2027-01-08' };
    expect((await p.seen.ask('run', { flow: 'request-leave', run: 'r', given })).status).toBe('failed');
    await until(async () => (await p.seen.ask('flow', { flow: 'request-leave' })).repair);
    const { repair } = await p.seen.ask('flow', { flow: 'request-leave' }), look = await p.seen.ask('repair.look', { flow: 'request-leave' });
    expect([repair.label, repair.guess, repair.names, look.picture, look.given]).toEqual(['Send', 'Send request', [], '', null]);
    expect(look.names.map((n: any) => n.name)).toEqual(['Send request', 'Cancel']);
    expect(await p.seen.ask('settings')).toEqual({ auto_repair: false });
    expect(await p.seen.ask('settings', { change: { auto_repair: true } })).toEqual({ auto_repair: true });
    await until(() => p.computers()[0].auto);
    await p.seen.ask('repair.put', { flow: 'request-leave', look: repair.id, pick: repair.pick });
    expect(p.asked.find(a => a[0] === 'repair.put')[1]).toEqual({ flow: 'request-leave', look: 'sample', pick: 0 });
    await until(async () => !(await p.seen.ask('flow', { flow: 'request-leave' })).repair);
    expect((await p.seen.ask('run', { flow: 'request-leave', run: 'r2', given })).status).toBe('done');
  });

  it('says so when the computer is off, and an old order is never done', async () => {
    const p = await pair();
    await p.shared.stop();
    await expect(p.seen.ask('run', { flow: 'euro-rate', run: 'r', given: {} })).rejects.toMatchObject({ problem: 'away' });
    const uid = p.web.auth.currentUser!.uid;
    await env.withSecurityRulesDisabled(async c => { await setDoc(doc(c.firestore() as any, `users/${uid}/orders/old`), order({ flow: 'euro-rate', at: Timestamp.fromMillis(Date.now() - 3_600_000) }));
      await setDoc(doc(c.firestore() as any, `users/${uid}/orders/left`), order({ status: 'ended', result: '{}', at: Timestamp.fromMillis(Date.now() - 3_600_000) })); });
    const before = p.asked.filter(a => a[0] === 'run').length, again = shareComputer(p.desk, demoBridge(.01), { id: 'pc', name: 'x', version: '1' }, () => false, 30);
    await until(async () => (await getDocs(collection(p.web.db, `users/${uid}/orders`))).empty);
    expect(p.asked.filter(a => a[0] === 'run').length).toBe(before);
    await again.stop(true);
  });

  it('forgets everything with the account', async () => {
    const p = await pair(), uid = p.web.auth.currentUser!.uid;
    p.seen.stop(); await p.shared.stop();
    await removeAccount(p.web);
    expect(p.web.auth.currentUser).toBeNull();
    await env.withSecurityRulesDisabled(async c => { for (const part of ['computers', 'orders']) expect((await getDocs(collection(c.firestore() as any, `users/${uid}/${part}`))).size).toBe(0); });
  });

  it('takes the typed value out of a flow, also where it was fixed to an input', () => {
    const flow = bare({ inputs: [{ name: 'a', label: 'A', description: '', example: 'Ada', list: false }], cards: [{ items: [{ step: 0, kind: 'type', input: 'a', value: 'Ada' }] }] } as any);
    expect(JSON.stringify(flow)).not.toContain('Ada');
  });
});
