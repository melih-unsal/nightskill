import { useEffect, useRef, useState } from 'react';
import { Background, BackgroundVariant, Controls, Handle, Position, ReactFlow, ReactFlowProvider, useReactFlow, type Edge, type Node, type NodeChange, type NodeProps } from '@xyflow/react';
import { ArrowLeft, Check, CirclePlay, Clock, CornerDownLeft, Eye, Flag, Globe, KeyRound, MousePointerClick, PencilLine, RefreshCw, ShieldCheck, Sparkles, Table2, X, type LucideIcon } from 'lucide-react';
import type { Card, Flow, Item } from './types';
import { cardTitle, named, pieces, plain, secretItem, siteName } from './words';
import { useText, type T } from './text';

export const ICONS: Record<string, LucideIcon> = { open: Globe, login: KeyRound, fill: PencilLine, click: MousePointerClick, press: CornerDownLeft, read: Eye, check: ShieldCheck, script: Sparkles, hover: MousePointerClick, back: ArrowLeft, reload: RefreshCw };
export type Trigger = { kind: 'run' | 'time' | 'table'; text: string };
export type Lit = { card: string; state: 'running' | 'done' | 'failed' | '' };

const WIDTH = 248, GAP_X = 56, GAP_Y = 60;

function Value({ item, flow, t }: { item: Item; flow: Flow; t: T }) {
  if (secretItem(item)) return <em>{t('card.saved.login')}</em>;
  if (item.kind === 'tick' && !item.input) return <em>{t(item.on ? 'card.yes' : 'card.no')}</em>;
  return <>{pieces(item.value || '', flow).map((p, n) => p.input ? <b key={n}>{p.text}</b> : <em key={n}>{p.text}</em>)}</>;
}

function Body({ card, flow, t }: { card: Card; flow: Flow; t: T }) {
  const first = card.items[0];
  if (card.kind === 'login') return <p>{siteName(flow.site)}</p>;
  if (card.kind === 'open') return first.path ? <p className="mono">{pieces(first.path, flow).map((p, n) => p.input ? <b key={n}>{p.text}</b> : p.text)}</p> : null;
  if (card.kind === 'fill') return (
    <dl>{card.items.slice(0, 6).map(i => <div key={i.step}><dt>{i.label || plain(i.input || '')}</dt><dd><Value item={i} flow={flow} t={t} /></dd></div>)}
      {card.items.length > 6 && <div><dt>+{card.items.length - 6}</dt></div>}</dl>);
  if (card.kind === 'check') return <p>{pieces(first.value || '', flow).map((p, n) => p.input ? <b key={n}>{p.text}</b> : p.text)}</p>;
  if (named(card, flow)) return <p><b>{named(card, flow)}</b></p>;
  if (card.sends) return <p className="sends">{t('card.sends')}</p>;
  return null;
}

type Data = { card?: Card; flow: Flow; lit: Lit['state']; trigger?: Trigger; end?: string; chosen: boolean; rows: boolean };
function Step({ data }: NodeProps<Node<Data>>) {
  const t = useText(), { card, flow, trigger, end } = data;
  const Icon = card ? ICONS[card.kind] || Sparkles : trigger ? { run: CirclePlay, time: Clock, table: Table2 }[trigger.kind] : Flag;
  return (
    <div className={`node ${card?.kind || (trigger ? 'trigger' : 'end')} ${data.lit} ${data.chosen ? 'chosen' : ''}`}>
      <Handle type="target" position={data.rows ? Position.Left : Position.Top} />
      <header><i><Icon size={17} strokeWidth={2.2} /></i><h3>{card ? cardTitle(card, t, flow) : trigger ? trigger.text : t(end ? 'flow.end.answer' : 'flow.end')}</h3>
        {data.lit === 'done' && <Check className="mark" size={18} />}{data.lit === 'failed' && <X className="mark" size={18} />}</header>
      {card ? <Body card={card} flow={flow} t={t} /> : end ? <p>{pieces(end, flow).map((p, n) => p.input ? <b key={n}>{p.text}</b> : p.text)}</p> : null}
      {card?.loop && <footer>{t('flow.each', { name: flow.inputs.find(i => i.name === card.loop)?.label || plain(card.loop) })}</footer>}
      <Handle type="source" position={data.rows ? Position.Right : Position.Bottom} />
    </div>
  );
}
const kinds = { step: Step };

const guess = (card?: Card) => !card ? 60 : card.kind === 'fill' ? 64 + Math.min(card.items.length, 7) * 25 : 64 + (['open', 'login', 'check'].includes(card.kind) || card.sends ? 25 : 0) + (card.loop ? 26 : 0);

/** Where the cards go: from left to right, and on in the next row, in as many columns as show them largest in this box. */
export function place(heights: number[], width: number, height: number): { spots: { x: number; y: number }[]; across: number } {
  // A box can have no height yet, or almost none. The cards still get their places.
  width = Math.max(width, 120); height = Math.max(height, 120);
  let best = { spots: [] as { x: number; y: number }[], across: 1 }, largest = 0;
  for (let across = 1; across <= Math.min(5, heights.length); across++) {
    const spots: { x: number; y: number }[] = [];
    let y = 0;
    for (let at = 0; at < heights.length; at += across) {
      const row = heights.slice(at, at + across), tall = Math.max(...row);
      row.forEach((h, n) => spots.push({ x: n * (WIDTH + GAP_X), y: y + (across > 1 ? (tall - h) / 2 : 0) }));
      y += tall + (across > 1 ? GAP_Y : 40);
    }
    // One below the other is read by scrolling, so there it only has to be as wide as the box.
    const wide = width / (across * (WIDTH + GAP_X) - GAP_X), scale = Math.min(1, wide, across > 1 || width >= 560 ? height / (y - GAP_Y) : 1);
    if (scale > largest + .02 || (scale > largest - .01 && across > 1)) { largest = Math.max(largest, scale); best = { spots, across }; }
  }
  return best;
}

function Inner({ flow, trigger, lit, chosen, choose }: Props) {
  const box = useRef<HTMLDivElement>(null), [size, setSize] = useState({ w: 0, h: 0 }), [measured, setMeasured] = useState<Record<string, { width: number; height: number }>>({}), { fitView } = useReactFlow();
  useEffect(() => {
    const seen = new ResizeObserver(([e]) => setSize({ w: Math.round(e.contentRect.width), h: Math.round(e.contentRect.height) }));
    seen.observe(box.current!);
    return () => seen.disconnect();
  }, []);
  // A finger that goes over the flow scrolls the page, so on a phone or a tablet the flow stands still and is as tall as it needs.
  const small = size.w < 560, still = small || !!window.matchMedia?.('(pointer: coarse)').matches, reads = flow.cards.flatMap(c => c.items.flatMap(i => i.names || []));
  const state = (n: number): Lit['state'] => {
    if (!lit.state || lit.state === 'done') return lit.state;
    const at = flow.cards.findIndex(c => c.id === lit.card);
    return at < 0 ? '' : n < at ? 'done' : n === at ? lit.state : '';
  };
  const cards: (Card | undefined)[] = [undefined, ...flow.cards, undefined], id = (n: number) => cards[n]?.id || (n ? 'end' : 'start');
  const tall = cards.map((c, n) => measured[id(n)]?.height || guess(c)), { spots, across } = place(tall, size.w - 48, still ? Infinity : size.h - 48), rows = across > 1;
  const nodes: Node<Data>[] = cards.map((card, n) => ({
    id: id(n), type: 'step', position: spots[n], width: WIDTH, measured: measured[id(n)], draggable: false, connectable: false, selectable: !!card && !!choose,
    data: { card, flow, rows, chosen: !!card && card.id === chosen, trigger: n ? undefined : trigger, end: n && !card ? reads.map(x => `<<${x}>>`).join(', ') : '',
      lit: card ? state(n - 1) : n ? (lit.state === 'done' ? 'done' : '') : lit.state ? 'done' : '' },
  }));
  const edges: Edge[] = nodes.slice(1).map((node, n) => {
    const wraps = rows && node.position.x < nodes[n].position.x, on = node.data.lit === 'running' || node.data.lit === 'done';
    return { id: `e${n}`, source: nodes[n].id, target: node.id, type: 'smoothstep', pathOptions: { borderRadius: 22, offset: wraps ? 24 : 12 }, animated: node.data.lit === 'running', className: on ? 'on' : '' } as Edge;
  });
  const sizes = tall.join(), whole = `${flow.name} ${sizes} ${across}`;
  useEffect(() => { if (size.w) { const later = setTimeout(() => fitView({ ...FIT, duration: 200 }), 20); return () => clearTimeout(later); } }, [size.w, size.h, whole, fitView]);
  const resized = (changes: NodeChange<Node<Data>>[]) => {
    const seen = changes.flatMap(c => c.type === 'dimensions' && c.dimensions ? [[c.id, c.dimensions] as const] : []).filter(([key, d]) => measured[key]?.height !== d.height);
    if (seen.length) setMeasured(m => ({ ...m, ...Object.fromEntries(seen) }));
  };
  return (
    <div className={still ? 'canvas still' : 'canvas'} ref={box} style={still ? { height: Math.max(...spots.map((s, n) => s.y + tall[n])) + 70 } : undefined}>
      {size.w > 0 && <ReactFlow nodes={nodes} edges={edges} nodeTypes={kinds} onNodesChange={resized} onNodeClick={(_, n) => n.data.card && choose?.(n.id)} onPaneClick={() => choose?.('')} minZoom={.35} maxZoom={1.4} fitView fitViewOptions={FIT}
        proOptions={{ hideAttribution: true }} nodesDraggable={false} nodesConnectable={false} zoomOnScroll={false} zoomOnDoubleClick={false} panOnDrag={!still} zoomOnPinch={!still} preventScrolling={false}>
        <Background variant={BackgroundVariant.Dots} gap={22} size={1.6} color="var(--dot)" />
        {!still && <Controls showInteractive={false} position="bottom-right" />}
      </ReactFlow>}
    </div>
  );
}
const FIT = { padding: { x: '6%', top: '6%', bottom: '60px' }, maxZoom: 1, minZoom: .4 } as const;  // the zoom buttons stand below the last card
type Props = { flow: Flow; trigger: Trigger; lit: Lit; chosen: string; choose?: (id: string) => void };
export const Canvas = (props: Props) => <ReactFlowProvider><Inner {...props} /></ReactFlowProvider>;

/** The same flow as a row of small signs. */
export function Strip({ flow }: { flow: Flow }) {
  const t = useText();
  return <span className="strip" aria-hidden="true">{flow.cards.slice(0, 7).map(c => { const Icon = ICONS[c.kind] || Sparkles; return <i key={c.id} className={c.kind} title={cardTitle(c, t, flow)}><Icon size={13} strokeWidth={2.4} /></i>; })}</span>;
}
