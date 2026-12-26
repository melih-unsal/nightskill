// Apart from cloud.ts, so that the pages do not load all of Firebase.
export const HEARTBEAT = 60 * 60_000;
export const isOpen = (c: { open: boolean; seen: number }) => c.open && Date.now() - c.seen < HEARTBEAT * 1.2;
