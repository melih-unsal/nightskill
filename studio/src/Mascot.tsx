/** The robot with the nightcap. It sleeps until there is something to do. */
export function Mascot({ awake = false, size = 160 }: { awake?: boolean; size?: number }) {
  return (
    <svg className={awake ? 'mascot awake' : 'mascot'} width={size} height={size} viewBox="0 0 200 200" aria-hidden="true">
      <ellipse cx="100" cy="186" rx="58" ry="8" fill="var(--shade)" />
      <path d="M70 158v18a8 8 0 0 0 8 8h8v-26zM130 158v18a8 8 0 0 1-8 8h-8v-26z" fill="#c9451a" />
      <rect x="54" y="118" width="92" height="50" rx="20" fill="#ff7a3d" />
      <path d="M54 146c30 14 62 14 92 0v2a20 20 0 0 1-20 20H74a20 20 0 0 1-20-20z" fill="#e85a22" />
      <rect x="84" y="130" width="32" height="20" rx="6" fill="#fff3e6" />
      <circle className="lamp" cx="93" cy="140" r="4" fill="#3b37c4" /><rect x="101" y="137" width="10" height="6" rx="3" fill="#ffb48f" />
      <path className="arm" d="M52 128c-16 2-22 14-20 26" fill="none" stroke="#ff7a3d" strokeWidth="13" strokeLinecap="round" />
      <path d="M148 128c16 2 22 14 20 26" fill="none" stroke="#ff7a3d" strokeWidth="13" strokeLinecap="round" />
      <g className="head">
        <rect x="42" y="54" width="116" height="74" rx="30" fill="#ff8a50" />
        <path d="M42 96c36 18 80 18 116 0v2a30 30 0 0 1-30 30H72a30 30 0 0 1-30-30z" fill="#f56a2e" />
        <rect x="56" y="70" width="88" height="42" rx="20" fill="#1d1a3a" />
        <g className="eyes-shut" fill="none" stroke="#ffd9a8" strokeWidth="5" strokeLinecap="round"><path d="M72 90c4 6 12 6 16 0" /><path d="M112 90c4 6 12 6 16 0" /></g>
        <g className="eyes-open" fill="#ffd9a8"><circle cx="80" cy="90" r="8" /><circle cx="120" cy="90" r="8" /></g>
        <path d="M44 64C48 30 84 12 118 20c30 7 52 24 60 50 2 8-8 11-12 4-6-12-14-18-24-20 6 4 10 8 12 12-34-12-76-12-110-2z" fill="#3b37c4" />
        <path d="M118 20c30 7 52 24 60 50 2 8-8 11-12 4-10-24-30-42-62-54z" fill="#2c289c" />
        <path d="M40 66c36-14 84-14 120 2" fill="none" stroke="#f4efff" strokeWidth="13" strokeLinecap="round" />
        <circle cx="172" cy="78" r="11" fill="#f4efff" />
        <path d="M92 34l3 6 6 1-5 4 2 7-6-4-6 4 2-7-5-4 6-1z" fill="#ffd36e" />
      </g>
      <g className="zzz" aria-hidden="true" fill="var(--ink)" fontWeight="800"><text x="158" y="40" fontSize="18">z</text><text x="172" y="24" fontSize="13">z</text></g>
    </svg>
  );
}
