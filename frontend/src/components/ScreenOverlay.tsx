import type { Json } from "../api";

/** Boxes drawn over a 1280x800 (or other) screen, scaled to the container with CSS percentages. */
export type Box = { bbox: [number, number, number, number]; label?: string; kind?: "action" | "vision" | "element" };

export function boxFromTarget(target: Json | null | undefined, point?: [number, number] | null): Box | null {
  if (target?.bbox && target.bbox[2] > 0) {
    return { bbox: target.bbox, label: target.name || target.role, kind: target.source === "vision" ? "vision" : "action" };
  }
  if (point) return { bbox: [point[0] - 12, point[1] - 12, 24, 24], label: "click", kind: "vision" };
  return null;
}

export default function ScreenOverlay({ boxes, screen }: { boxes: Box[]; screen: [number, number] }) {
  const [w, h] = screen;
  return (
    <div className="overlay" aria-hidden>
      {boxes.map((b, i) => (
        <div
          key={i}
          className={`box ${b.kind ?? "action"}`}
          style={{
            left: `${(b.bbox[0] / w) * 100}%`,
            top: `${(b.bbox[1] / h) * 100}%`,
            width: `${(b.bbox[2] / w) * 100}%`,
            height: `${(b.bbox[3] / h) * 100}%`,
          }}
        >
          {b.label && <span>{b.label}</span>}
        </div>
      ))}
    </div>
  );
}
