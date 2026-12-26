import { useSyncExternalStore } from 'react';

/** Who is signed in. `off`: this build has no accounts. cloud.ts sets it. */
export type Account = { state: 'off' | 'loading' | 'out' | 'waiting' | 'in'; name: string; signIn: () => Promise<void>; signOut: () => Promise<void>; remove: () => Promise<void> };
const nothing = async () => {};
let now: Account = { state: 'off', name: '', signIn: nothing, signOut: nothing, remove: nothing };
const listeners = new Set<() => void>();
export function setAccount(more: Partial<Account>) { now = { ...now, ...more }; listeners.forEach(tell => tell()); }
export const account = () => now;
export const useAccount = () => useSyncExternalStore(tell => { listeners.add(tell); return () => listeners.delete(tell); }, account);
