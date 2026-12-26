import { useSyncExternalStore } from 'react';

export type Settings = {
  lang: 'en' | 'tr'; theme: 'auto' | 'light' | 'dark'; welcomed: boolean; share: boolean | null; answers: boolean; source: string; id: string; computer: string; firstFlow: boolean; firstRun: boolean; asked: string[];
};
const start: Settings = {
  lang: typeof navigator !== 'undefined' && navigator.language?.toLowerCase().startsWith('tr') ? 'tr' : 'en', theme: 'auto', welcomed: false, share: null, answers: false,
  source: '', id: '', computer: '', firstFlow: false, firstRun: false, asked: [],
};
let now: Settings = start;
try { now = { ...start, ...JSON.parse(localStorage.getItem('ns.settings') || '{}') }; } catch { /* a browser that keeps nothing */ }
const listeners = new Set<() => void>();

export const settings = () => now;
export function change(more: Partial<Settings>) {
  now = { ...now, ...more };
  try { localStorage.setItem('ns.settings', JSON.stringify(now)); } catch { /* it stays for this visit */ }
  if (now.theme === 'auto') delete document.documentElement.dataset.theme; else document.documentElement.dataset.theme = now.theme;
  document.documentElement.lang = now.lang;
  listeners.forEach(tell => tell());
}
export const useSettings = () => useSyncExternalStore(tell => { listeners.add(tell); return () => listeners.delete(tell); }, settings);
