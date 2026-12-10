import { useEffect, useRef, useState } from "react";

let counter = 0;

export default function Mermaid({ chart }: { chart: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const mermaid = (await import("mermaid")).default;
        mermaid.initialize({ startOnLoad: false, theme: "dark", securityLevel: "strict", maxTextSize: 200000 });
        const { svg } = await mermaid.render(`m${++counter}`, chart);
        if (!cancelled && ref.current) ref.current.innerHTML = svg;
        setError(null);
      } catch (e) {
        if (!cancelled) setError(String(e));
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [chart]);
  return error ? <pre className="muted small">{error}</pre> : <div className="mermaid" ref={ref} />;
}
