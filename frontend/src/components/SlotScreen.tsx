import { useEffect, useState } from "react";
import type { Slot } from "../api";
import ScreenOverlay, { type Box } from "./ScreenOverlay";

/**
 * Live view of one slot. Linux slots stream through noVNC. Windows and macOS host daemons
 * have no VNC, so their screenshots are polled through the API; the image size is the
 * accessibility coordinate space there, so it sizes the overlay too.
 */
export default function SlotScreen({ slot, boxes, screen, notice, intervalMs = 1500 }:
  { slot: Slot; boxes: Box[]; screen: [number, number]; notice?: string; intervalMs?: number }) {
  const [tick, setTick] = useState(0);
  const [size, setSize] = useState<[number, number] | null>(null);
  const polled = !slot.vnc_url;

  useEffect(() => {
    if (!polled) return;
    const t = setInterval(() => setTick((n) => n + 1), intervalMs);
    return () => clearInterval(t);
  }, [polled, intervalMs]);

  const dims = polled ? size ?? screen : screen;
  return (
    <div className="screen" style={{ aspectRatio: `${dims[0]} / ${dims[1]}` }}>
      {polled ? (
        <img
          alt={`desktop ${slot.name}`}
          src={`/api/sandbox/slots/${encodeURIComponent(slot.name)}/screenshot?t=${tick}`}
          onLoad={(e) => setSize([e.currentTarget.naturalWidth, e.currentTarget.naturalHeight])}
        />
      ) : (
        // embed.html (docker/desktop) is the bare screen; the full noVNC client stays behind "open".
        <iframe title={`desktop ${slot.name}`} src={slot.vnc_url.replace("/vnc.html", "/embed.html")} />
      )}
      <ScreenOverlay boxes={boxes} screen={dims} />
      {notice && <div className="screen-notice" role="status">{notice}</div>}
    </div>
  );
}
