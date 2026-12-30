import { deleteApp, initializeApp, type FirebaseApp, type FirebaseOptions } from 'firebase/app';
import { GoogleAuthProvider, browserLocalPersistence, connectAuthEmulator, deleteUser, getAuth, indexedDBLocalPersistence, initializeAuth, inMemoryPersistence, onAuthStateChanged, reauthenticateWithCredential, reauthenticateWithPopup,
  signInWithCredential, signInWithPopup, signOut, type Auth, type User } from 'firebase/auth';
import { collection, connectFirestoreEmulator, deleteDoc, doc, getDocs, getFirestore, onSnapshot, serverTimestamp, setDoc, addDoc, updateDoc, type Firestore, type Timestamp } from 'firebase/firestore';
import type { Bridge, Event, Flow, Look, Reopened, ReopenedRows, Run, Schedule } from './types';
import { Problem } from './types';
import { HEARTBEAT } from './computers';

/*
 * What goes through the account, and nothing else:
 *   users/{uid}/computers/{computer}  one document that a computer writes about itself: its flows without the values of the first time, the last runs, the times
 *   users/{uid}/orders/{order}        what the web asks a computer to do. The web deletes it when it ended
 * One document for each computer keeps both apps far under the free limits: opening the web app is one read, a run is one write.
 */
export type Computer = { id: string; name: string; version: string; open: boolean; seen: number; flows: Flow[]; runs: Run[]; schedules: Schedule[]; auto?: boolean };
export type Cloud = { app: FirebaseApp; auth: Auth; db: Firestore };
const LATE = 10 * 60_000, KEPT = 60_000, LONGEST = 30 * 60_000, PUBLISH_AFTER = 2500;

/** `emulator` is only in the settings that a test hands out. */
export function connect(config: FirebaseOptions & { emulator?: boolean }, where: 'web' | 'desktop' | 'test', name = 'nightskill'): Cloud {
  const app = initializeApp(config, name);
  // The desktop app signs in with a token from the browser, so it needs nothing of the pop-up window.
  const auth = where === 'web' ? getAuth(app) : initializeAuth(app, { persistence: where === 'test' ? inMemoryPersistence : [indexedDBLocalPersistence, browserLocalPersistence] }), db = getFirestore(app);
  if (where === 'test' || config.emulator) { connectAuthEmulator(auth, 'http://127.0.0.1:9099', { disableWarnings: true }); connectFirestoreEmulator(db, '127.0.0.1', 8085); }
  return { app, auth, db };
}
export const close = (cloud: Cloud) => deleteApp(cloud.app);
export const watchUser = (cloud: Cloud, tell: (user: User | null) => void) => onAuthStateChanged(cloud.auth, tell);
export const withToken = (cloud: Cloud, token: string) => signInWithCredential(cloud.auth, GoogleAuthProvider.credential(token));
/** On the web. It also gives the token that the desktop app needs to sign in as the same person. */
export async function withPopup(cloud: Cloud): Promise<string> {
  const provider = new GoogleAuthProvider();
  provider.setCustomParameters({ prompt: 'select_account' });
  return GoogleAuthProvider.credentialFromResult(await signInWithPopup(cloud.auth, provider))?.idToken || '';
}
export const leave = (cloud: Cloud) => signOut(cloud.auth);

/** Everything of the account goes, and then the account. */
export async function removeAccount(cloud: Cloud, token?: () => Promise<string>) {
  const user = cloud.auth.currentUser!;
  for (const part of ['orders', 'computers']) for (const d of (await getDocs(collection(cloud.db, 'users', user.uid, part))).docs) await deleteDoc(d.ref);
  try { await deleteUser(user); } catch (e) {
    if ((e as { code?: string }).code !== 'auth/requires-recent-login') throw e;
    if (token) await reauthenticateWithCredential(user, GoogleAuthProvider.credential(await token())); else await reauthenticateWithPopup(user, new GoogleAuthProvider());
    await deleteUser(user);
  }
}

/** A flow as the account gets it: without the values of the first time, which are often about a person. */
export const bare = (flow: Flow): Flow => ({ ...flow, last: null, inputs: flow.inputs.map(i => ({ ...i, example: '', options: i.options?.join() === 'yes,no' ? i.options : [] })), repair: flow.repair ? { ...flow.repair, names: [], ...(flow.repair.kind === 'answer' && { guess: '' }) } : null, cards: flow.cards.map(c => ({ ...c, items: c.items.map(({ options: _, ...i }) => (i.input ? { ...i, value: `<<${i.input}>>` } : i)) })) });
export function bareRun(run: Run, answers: boolean): Run {
  const { id, flow, title, at, by, status, seconds, problem, rows, card, answer, repaired, waiting, strange, reopened: r } = run;
  // What was typed stays on the computer: only the names of the fields go along.
  const bareWrong = (all: Reopened['wrong']) => all.map(w => ({ key: w.key, label: w.label, typed: '', is: w.is ? '...' : w.is }));
  const reopened = !r ? undefined : typeof r.same === 'number' ? { ...r, rows: (r as ReopenedRows).rows?.map(x => ({ row: x.row, name: '', wrong: bareWrong(x.wrong) })) } : { ...r, wrong: bareWrong((r as Reopened).wrong) };
  return JSON.parse(JSON.stringify({ id, flow, title, at, by, status, seconds, problem, rows, card, repaired, waiting, strange: strange?.slice(0, 2), reopened, answer: answers ? answer?.slice(0, 2000) : undefined }));
}

/** A schedule without the values, by how much they changed, the files and the names of their columns. */
export const barePlan = (s: Schedule): Schedule => ({ ...s, given: {}, table: s.table ? 'x' : '', columns: undefined, lists: undefined, strange: s.strange && [s.strange[0], s.strange[1]] });

/** On the computer: keeps its document up to date, and does what the web asks for. */
export function shareComputer(cloud: Cloud, bridge: Bridge, me: { id: string; name: string; version: string }, answers: () => boolean, after = PUBLISH_AFTER) {
  const uid = cloud.auth.currentUser!.uid, mine = doc(cloud.db, 'users', uid, 'computers', me.id), orders = collection(cloud.db, 'users', uid, 'orders');
  let said = '', later: ReturnType<typeof setTimeout> | undefined, ended = false;
  const taken = new Set<string>();
  const publish = async (always = false, open = true) => {
    const [flows, runs, schedules, set] = await Promise.all([bridge.ask<Flow[]>('flows'), bridge.ask<Run[]>('history', { limit: 60 }), bridge.ask<Schedule[]>('schedule'), bridge.ask<{ auto_repair: boolean }>('settings')]);
    const fit: Flow[] = [];
    let size = 0;
    for (const flow of flows.map(bare)) { size += JSON.stringify(flow).length; if (size < 600_000) fit.push(flow); }
    const now = { flows: JSON.stringify(fit), runs: JSON.stringify(runs.map(r => bareRun(r, answers()))), schedules: JSON.stringify(schedules.map(barePlan)), auto: !!set.auto_repair }, text = JSON.stringify(now);
    if (!always && text === said) return;
    said = text;
    await setDoc(mine, { name: me.name.slice(0, 80), version: me.version, seen: serverTimestamp(), open, ...now });
  };
  const soon = () => { clearTimeout(later); later = setTimeout(() => { if (!ended) publish().catch(() => { said = ''; }); }, after); };
  const listen = bridge.on(e => { if (e.event === 'flows' || ((e.event === 'run' || e.event === 'table') && e.ended)) soon(); });
  const beat = setInterval(() => { publish(true).catch(() => {}); }, HEARTBEAT);
  const follow = onSnapshot(orders, all => all.docs.forEach(async d => {
    const order = d.data({ serverTimestamps: 'estimate' });
    if (order.computer !== me.id || taken.has(d.id)) return;
    // One that waited for a computer that was off is not done by surprise hours later, and one that nobody took back is not kept.
    if (Date.now() - (order.at as Timestamp).toMillis() > LATE) return void deleteDoc(d.ref).catch(() => {});
    if (order.status !== 'new') return;
    taken.add(d.id);
    try {
      await updateDoc(d.ref, { status: 'taken' });
      let result: unknown = true;
      if (order.do === 'run') result = bareRun(await bridge.ask<Run>('run', { flow: order.flow, given: JSON.parse(order.given || '{}'), by: 'web' }), answers());
      if (order.do === 'title') await bridge.ask('change', { flow: order.flow, changes: [{ do: 'title', title: order.title }] });
      if (order.do === 'remove') await bridge.ask('remove', { flow: order.flow });
      // The names on the page go to the web only when it asks for them, and the picture and the values stay here.
      if (order.do === 'repair.look') {
        let seen = await bridge.ask<Look>('repair.look', { flow: order.flow });
        if (seen.kind === 'answer' && seen.pick < 0) seen = { ...seen, ...await bridge.ask<Partial<Look>>('repair.find', { flow: order.flow }).catch(() => ({})) };
        result = { names: seen.names.slice(0, 60), pick: seen.pick };
      }
      if (order.do === 'repair.put') await bridge.ask('repair.put', { flow: order.flow, ...JSON.parse(order.given) });
      if (order.do === 'repair.undo') await bridge.ask('repair.undo', { flow: order.flow });
      if (order.do === 'settings') result = await bridge.ask('settings', { change: { auto_repair: JSON.parse(order.given).auto_repair === true } });
      if (order.do.startsWith('repair.') || order.do === 'settings') soon();
      await updateDoc(d.ref, { status: 'ended', result: JSON.stringify(result) });
    } catch (e) { await updateDoc(d.ref, { status: 'ended', result: JSON.stringify({ status: 'failed', problem: e instanceof Problem ? e.problem : 'other' }) }).catch(() => {}); }
    // The web takes the result and deletes it. When its page was closed, nobody does.
    setTimeout(() => { deleteDoc(d.ref).catch(() => {}); }, KEPT);
  }), () => { /* signed out, or offline: it listens again by itself */ });
  const first = publish(true);
  return {
    first, publish,
    async stop(gone = false) {
      ended = true; clearTimeout(later); clearInterval(beat); listen(); follow();
      if (gone) await deleteDoc(mine).catch(() => {});
      else await updateDoc(mine, { open: false, seen: serverTimestamp() }).catch(() => {});
    },
  };
}

/** On the web: the flows of all the computers, and orders for them. A flow is called by its name, and by its computer when two have the same one. */
export function webBridge(cloud: Cloud, tellComputers: (all: Computer[]) => void, patience = 25_000): Bridge & { stop: () => void } {
  const uid = cloud.auth.currentUser!.uid, listeners = new Set<(e: Event) => void>(), tell = (e: Event) => listeners.forEach(l => l(e));
  let computers: Computer[] = [], ready: () => void = () => {};
  const there = new Promise<void>(done => { ready = done; });
  const read = (text: unknown) => { try { return JSON.parse(String(text)); } catch { return []; } };
  const stop = onSnapshot(collection(cloud.db, 'users', uid, 'computers'), all => {
    computers = all.docs.map(d => { const c = d.data({ serverTimestamps: 'estimate' }); return { id: d.id, name: c.name, version: c.version, open: c.open, seen: (c.seen as Timestamp)?.toMillis() || 0, flows: read(c.flows), runs: read(c.runs), schedules: read(c.schedules), auto: c.auto }; });
    computers.sort((a, b) => b.seen - a.seen);
    tellComputers(computers); ready(); tell({ event: 'flows' });
  }, () => ready());
  const listed = () => {
    const seen = new Set<string>();
    return computers.flatMap(c => c.flows.map(flow => {
      const name = seen.has(flow.name) ? `${flow.name}@${c.id}` : flow.name;
      seen.add(name);
      return { computer: c, real: flow.name, flow: { ...flow, name, last: c.runs.find(r => r.flow === flow.name) || null } };
    }));
  };
  const find = (name: unknown) => { const f = listed().find(x => x.flow.name === name); if (!f) throw new Problem('', 'gone'); return f; };
  const order = (name: unknown, what: Record<string, unknown>) => { const f = find(name); return place(f.computer.id, f.real, what); };
  const place = async (computer: string, flow: string, what: Record<string, unknown>) => {
    const placed = await addDoc(collection(cloud.db, 'users', uid, 'orders'), { computer, flow, at: serverTimestamp(), status: 'new', ...what });
    return new Promise<any>((done, fail) => {
      let late: ReturnType<typeof setTimeout>;
      const end = (then: () => void) => { clearTimeout(late); unfollow(); void deleteDoc(placed).catch(() => {}); then(); };
      late = setTimeout(() => end(() => fail(new Problem('', 'away'))), patience);
      const unfollow = onSnapshot(placed, d => {
        const now = d.data();
        if (now?.status === 'taken') { clearTimeout(late); late = setTimeout(() => end(() => fail(new Problem('', 'away'))), LONGEST); }
        if (now?.status === 'ended') end(() => { const said = JSON.parse(now.result); if (what.do !== 'run' && said?.status === 'failed') fail(new Problem('', said.problem)); else done(said); });
      }, () => end(() => fail(new Problem('', 'offline'))));
    });
  };
  const commands: Record<string, (q: any) => any> = {
    flows: () => listed().map(f => f.flow), flow: q => find(q.flow).flow,
    history: q => listed().length || computers.length ? computers.flatMap(c => c.runs).filter(r => !q.flow || r.flow === find(q.flow).real).sort((a, b) => b.at.localeCompare(a.at)) : [],
    schedule: () => computers.flatMap(c => c.schedules),
    async run(q) {
      const flow = find(q.flow).flow;
      tell({ event: 'run', run: q.run, flow: flow.name, card: '', status: 'started' });
      const got = await order(q.flow, { do: 'run', given: JSON.stringify(q.given || {}) });
      const run: Run = { id: q.run, title: flow.title, at: new Date().toISOString(), by: 'web', ...got, flow: flow.name };
      tell({ ...run, event: 'run', run: q.run, ended: true });
      return run;
    },
    async change(q) { const title = q.changes.find((c: any) => c.do === 'title')?.title; if (!title) throw new Problem('', 'other'); await order(q.flow, { do: 'title', title }); return { ...find(q.flow).flow, title }; },
    remove: q => order(q.flow, { do: 'remove' }), 'run.stop': () => true,
    async 'repair.look'(q) { const { repair } = find(q.flow).flow; if (!repair) throw new Problem('', 'other'); return { ...repair, host: '', width: 0, height: 0, picture: '', given: null, controls: [], pick: repair.pick, ...await order(q.flow, { do: 'repair.look' }) }; },
    async 'repair.put'(q) { await order(q.flow, { do: 'repair.put', given: JSON.stringify({ look: q.look, pick: q.pick }) }); return { ...find(q.flow).flow, repair: null }; },
    'repair.undo': q => order(q.flow, { do: 'repair.undo' }),
    // One switch for all the computers that know it. An older version of the app does not.
    async settings(q) {
      const able = computers.filter(c => c.auto !== undefined);
      if (!q.change) return { auto_repair: able.length ? able.every(c => c.auto) : null };
      const done = await Promise.allSettled(able.map(c => place(c.id, '', { do: 'settings', given: JSON.stringify(q.change) })));
      if (!done.some(d => d.status === 'fulfilled')) throw new Problem('', 'away');
      able.forEach((c, n) => { if (done[n].status === 'fulfilled') c.auto = q.change.auto_repair; }); // the computer writes it down a moment later
      return { auto_repair: q.change.auto_repair };
    },
  };
  return {
    surface: 'web', stop,
    async ask(command, more = {}) { await there; const does = commands[command]; if (!does) throw new Problem(command, 'other'); return does(more); },
    on(listen) { listeners.add(listen); return () => listeners.delete(listen); },
  };
}
