// What the engine gives (nightskill/studio/flow.py and runs.py).
export type Item = {
  step: number; kind: string; role?: string; label?: string; value?: string; input?: string; on?: boolean; host?: string; path?: string; sends?: boolean; options?: string[];
  read?: number; names?: string[]; many?: boolean;
};
export type Card = { id: string; kind: string; loop: string; items: Item[]; steps: number[]; sends: boolean };
export type Input = { name: string; label: string; description: string; example: string | string[]; list: boolean; options?: string[] };
export type Last = { at?: string; status?: string; answer?: string; rows?: Record<string, number>; problem?: string } | null;
export type Flow = {
  name: string; title: string; description: string; site: string; hosts: string[]; by: string; acts: boolean; shared: string; login: boolean;
  inputs: Input[]; cards: Card[]; seconds: number; last?: Last; changed?: number; repair?: Repair | null; placed?: boolean; reopens?: boolean;
};
// A step whose button is not there any more (nightskill/studio/repair.py). `guess`: what it is called now, as far as nightskill can tell. `front`: something is in front of it.
// The `kind` answer is no step: what the flow reads is somewhere else on the page, and `label` is what it reads. `placed` in a flow: the person said where an answer is.
export type Repair = { id: string; step: number; label: string; kind: string; front: boolean; guess: string; pick: number; names: { pick: number; name: string }[] };
export type Look = Repair & { host: string; width: number; height: number; picture: string; given: Record<string, string | string[]> | null; controls: { name: string; css: string; x: number; y: number; w: number; h: number }[] };
// What a saved record looked like when it was opened again (nightskill/reopen.py): of one run, and of the rows of a table. `is` is null when the text is not there at all.
export type Reopened = { same: string[]; unseen: string[]; wrong: { key: string; label: string; typed: string; is: string | null }[] };
export type ReopenedRows = { same: number; unseen: number; wrong: number; fields: Record<string, string>; rows?: { row: number; name: string; wrong: Reopened['wrong'] }[] };
// Which row of one list belongs to which of another (nightskill/studio/lists.py), and for payments which open invoice (match.py). `others`: what it could be. `open`: all of the second list.
export type Payment = { row: number; amount: number; payer: string; text: string; date: string; why: string; pays: string[]; others: string[][] };
export type Paired = { row: number; says: string[]; why: string; same: string[]; differs: string[]; pays: string[]; others: string[][]; news?: Value[]; learned?: Learned };
// What a person once said that a name means, for lists like that one (`of`), and the row that taught it.
export type Learned = { name: string; of: string; to: string; list?: string; row?: string; at?: string };
// A number as it is written, and what it is. `changes`: the columns that have one in both lists, `news`: those of a row of the first list, `was`: those of a row of the second. `jump`: from so many per cent on, a change in the `watched` columns is asked about. 0 is never.
// So many rows of a list do not fit, and of how many: too many for chance, so nothing of it is entered by itself. Then how many of them changed by about the same factor, and which.
export type Strange = [number, number, number?, number?] | null;
export type Value = [string, number | null];
type List = { path: string; name: string; columns: string[] };
export type Matched = { can: boolean; missing: string[]; before: number } & (
  | { kind: 'payments'; bank: List & { used: Record<string, string> }; invoices: List & { used: Record<string, string> }; sure: Payment[]; ask: Payment[]; open: { number: string; customer: string; due: number }[]; none: number; taken: number }
  | { kind: 'lists'; first: List; second: List; pairs: [string, string][]; sure: Paired[]; ask: Paired[]; open: { number: string; says: string[]; was?: Value[] }[]; strange?: Strange; changes?: string[]; jump?: number; watched?: string[] });
export type Mended = { was: string; now: string; front: boolean };
export type Run = {
  id: string; flow: string; title: string; at: string; by: string; status: string; answer?: string; problem?: string; detail?: string; what?: string; card?: string; seconds?: number;
  rows?: Record<string, number>; result?: string; sent?: boolean; now?: number; waiting?: number; fresh?: number; strange?: Strange; table?: string; given?: Record<string, unknown>; missed?: { row: number; name: string; detail: string; unsure?: boolean; empty?: string; problem?: string; what?: string }[]; repaired?: Mended[]; reopened?: Reopened | ReopenedRows;
};
export type Agent = { id: string; label: string; there: boolean; connected: boolean; seen: number; restart: boolean };
export type Schedule = { id: string; flow: string; at: string; days: number[]; on: boolean; given: Record<string, string>; table: string; columns?: Record<string, string>; next: string; missed?: string; lists?: Lists; waiting?: number; since?: string; strange?: Strange };
// Two lists that a schedule matches again each time (nightskill/studio/lists.py). `waiting` in a schedule: so many rows that a person has to look at, and `since` when the first of them does.
export type Lists = { first?: string; second?: string; kind?: string; used?: unknown };
export type Table = { path: string; name: string; lists?: string[]; columns: string[]; joined?: string[]; rows: Record<string, string>[]; count: number; match: Record<string, string>; guess?: Record<string, string>; done: number; empty?: Record<string, number>; fixed?: Record<string, string>; blanks?: boolean };
export type Login = { site: string; how: 'password' | 'session'; user: string; at: number };
export type Event = { event: string } & Record<string, any>;

// Where the app runs: `desktop` has the engine, `web` sees the flows of a computer through the account, `demo` has sample flows and does nothing.
export type Surface = 'desktop' | 'web' | 'demo';
export interface Bridge {
  surface: Surface;
  ask<T = any>(command: string, more?: Record<string, unknown>): Promise<T>;
  on(listen: (event: Event) => void): () => void;
}

// A new version of the desktop app (studio/desktop/update.cjs). `fresh`: this one was just put in place. `off`: somebody else brings new versions.
export type Newest = { state: 'off' | 'none' | 'there' | 'getting' | 'waiting' | 'putting' | 'hand' | 'failed'; version: string; part?: number; fresh?: string };

// What the desktop app adds to the window (studio/desktop/preload.cjs).
export type Desktop = {
  ask(question: Record<string, unknown>): Promise<{ ok: boolean; data?: any; error?: string; problem?: string }>;
  on(listen: (event: Event) => void): () => void;
  pickTable(): Promise<string>;
  pathOf(file: File): string;
  open(what: string): Promise<void>;
  copy(text: string): Promise<void>;
  account(): Promise<string>;
  settings(change?: Record<string, unknown>): Promise<{ startAtLogin: boolean; key: string; keeps?: boolean; version: string; platform: string; name: string }>;
  accountConfig(): Promise<Record<string, string> | null>;
  forgetKey(): Promise<void>;
  /** What the window keeps goes to the disk at once. */
  kept?(): Promise<void>;
  update(what?: 'look' | 'start'): Promise<Newest>;
};
declare global { interface Window { nightskill?: Desktop } }

export class Problem extends Error {
  constructor(message: string, public problem = 'other') { super(message); }
}
/** What the copilot of Claude Code saved (nightskill/copilot.py). */
export interface Saved {
  on: boolean; there: boolean; before: number | null; after: number | null; away: { tools: string[]; skills: string[] }; waiting: number;
  not_sent: number; usd_not_sent: number; tokens: number; usd: number; learning_usd: number; cache?: { holds: '5m' | '1h'; less: number; sessions: number } | null; ahead?: { on: boolean; times: number; usd: number; seconds: number }; right?: { of: number; times: number }; agents?: { id: string; name: string; on: boolean; heard: boolean }[];
  projects: { path: string; name: string; notes: string[]; sessions: number; remembers?: number }[];
  sessions: { id: string; agent?: string; at: number; project: string; asked: string; requests: number; tokens: number; not_sent: number; usd: number }[];
}
