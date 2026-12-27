// Apart from cloud.ts, so that the pages do not load all of Firebase.
export const HEARTBEAT = 60 * 60_000;
/** Whether version `a` comes after `b`. */
export function newer(a: string, b: string) {
  const [x, y] = [a, b].map(v => /^\d+\.\d+\.\d+$/.test(v) ? v.split('.').map(Number) : null);
  if (!x || !y) return false;
  const n = x.findIndex((part, k) => part !== y[k]);
  return n >= 0 && x[n] > y[n];
}
export const isOpen = (c: { open: boolean; seen: number }) => c.open && Date.now() - c.seen < HEARTBEAT * 1.2;
