import { useSyncExternalStore } from 'react';

// #/flow/add-a-customer: the page and what it is about.
const read = () => location.hash.replace(/^#\/?/, '');
const listen = (tell: () => void) => { addEventListener('hashchange', tell); return () => removeEventListener('hashchange', tell); };
export const go = (to: string) => { location.hash = `/${to}`; scrollTo(0, 0); };
export function useRoute(): string[] {
  return useSyncExternalStore(listen, read).split('/').filter(Boolean).map(decodeURIComponent);
}
