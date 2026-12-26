import { useSyncExternalStore } from 'react';
import type { Bridge } from './types';
import type { Cloud, Computer } from './cloud';
import { change, settings } from './settings';
import { count } from './analytics';

/** Who is signed in, and at which computers. `off`: this build has no accounts, or they cannot be reached. */
export type Account = { state: 'off' | 'loading' | 'out' | 'waiting' | 'in'; name: string; computers: Computer[]; web: Bridge | null; signIn: () => Promise<void>; signOut: () => Promise<void>; remove: () => Promise<void> };
const nothing = async () => {};
let now: Account = { state: 'off', name: '', computers: [], web: null, signIn: nothing, signOut: nothing, remove: nothing };
const listeners = new Set<() => void>();
const set = (more: Partial<Account>) => { now = { ...now, ...more }; listeners.forEach(tell => tell()); };
export const account = () => now;
export const useAccount = () => useSyncExternalStore(tell => { listeners.add(tell); return () => listeners.delete(tell); }, account);
let cloud: Cloud | null = null;

/** The web page that the desktop app opens: it signs in here and hands the token to the app on this computer, in a form that goes nowhere else. */
export async function signInForApp(port: string, state: string) {
  const { withPopup } = await import('./cloud');
  if (!cloud || !/^\d{4,5}$/.test(port)) throw new Error('no account here');
  const token = await withPopup(cloud), form = document.createElement('form');
  form.method = 'post';
  form.action = `http://127.0.0.1:${port}/signed-in`;
  for (const [name, value] of Object.entries({ state, token, lang: settings().lang })) { const field = document.createElement('input'); field.type = 'hidden'; field.name = name; field.value = value; form.append(field); }
  document.body.append(form);
  form.submit();
}

/** Starts the account. The settings of the project are public and come from the site itself, so none are in this code. */
export async function startAccount(where: 'web' | 'desktop', bridge: Bridge | null, version: string) {
  set({ state: 'loading' });
  const app = window.nightskill;
  try {
    const config = where === 'desktop' ? await app!.accountConfig() : await (await fetch('/__/firebase/init.json')).json();
    if (!config?.projectId) throw new Error('no project');
    const c = await import('./cloud');
    cloud = c.connect(config, where);
    let shared: ReturnType<typeof c.shareComputer> | null = null, web: ReturnType<typeof c.webBridge> | null = null;
    const token = () => app!.account();
    set({
      async signIn() {
        set({ state: 'waiting' });
        try { if (where === 'desktop') await c.withToken(cloud!, await token()); else await c.withPopup(cloud!); count('signed_in'); } catch (e) { if (now.state === 'waiting') set({ state: 'out' }); throw e; }
      },
      async signOut() { await shared?.stop(true); shared = null; web?.stop(); await c.leave(cloud!); },
      async remove() { await shared?.stop(true); shared = null; web?.stop(); await c.removeAccount(cloud!, where === 'desktop' ? token : undefined); },
    });
    c.watchUser(cloud, user => {
      web?.stop(); web = null;
      if (!user) { void shared?.stop(); shared = null; return set({ state: 'out', name: '', computers: [], web: null }); }
      if (where === 'web') web = c.webBridge(cloud!, computers => set({ computers }));
      else if (bridge && !shared) {
        if (!settings().computer) change({ computer: crypto.randomUUID() });
        void app!.settings().then(s => { shared = c.shareComputer(cloud!, bridge, { id: settings().computer, name: s.name || 'nightskill', version }, () => settings().answers); shared.first.catch(() => {}); });
      }
      set({ state: 'in', name: user.email || user.displayName || '', web });
    });
  } catch { set({ state: 'off' }); }
}
