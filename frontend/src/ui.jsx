import { IconArrow, IconChevron } from "./icons.jsx";
import { LABEL, MOODS, TONE } from "./theme.js";

/* ---------- hand-drawn face icons (replace emoji) ---------- */
const MOUTH = {
  Happy: "M9.3 16.8c1 2.3 2.7 3.4 4.7 3.4s3.7-1.1 4.7-3.4",
  Neutral: "M10 19h8",
  Sad: "M9.8 20c1.4-.9 2.8-.9 4.2 0s2.8.9 4.2 0",
};
export function Face({ mood, size = 28, color }) {
  const c = color || TONE[mood]?.c || "#888";
  return (
    <svg width={size} height={size} viewBox="0 0 28 28" fill="none" stroke={c} strokeWidth="2" strokeLinecap="round" aria-hidden="true">
      <circle cx="14" cy="14" r="11" />
      <circle cx="10" cy="12" r="1.1" fill={c} stroke="none" />
      <circle cx="18" cy="12" r="1.1" fill={c} stroke="none" />
      {mood === "Sad" && <path d="M6.8 8.6l4 1.3M21.2 8.6l-4 1.3" strokeWidth="1.7" />}
      <path d={MOUTH[mood] || MOUTH.Neutral} />
    </svg>
  );
}
export const Tile = ({ mood, size = 52 }) => (
  <span className="tile" style={{ background: TONE[mood].tint, width: size, height: size }}><Face mood={mood} size={size * 0.56} /></span>
);

/* ---------- charts ---------- */
function smooth(pts) {
  if (pts.length < 2) return "";
  let d = `M${pts[0][0]},${pts[0][1]}`;
  for (let i = 0; i < pts.length - 1; i++) {
    const p0 = pts[i - 1] || pts[i], p1 = pts[i], p2 = pts[i + 1], p3 = pts[i + 2] || p2, t = 0.2;
    d += ` C${p1[0] + (p2[0] - p0[0]) * t},${p1[1] + (p2[1] - p0[1]) * t} ${p2[0] - (p3[0] - p1[0]) * t},${p2[1] - (p3[1] - p1[1]) * t} ${p2[0]},${p2[1]}`;
  }
  return d;
}

export function Spark({ values, color, id }) {
  const W = 200, H = 78;
  if (values.length < 2) {
    return (<svg viewBox={`0 0 ${W} ${H}`} className="spark"><path d={`M0 ${H - 6}H${W}`} stroke={color} strokeOpacity=".35" strokeDasharray="3 5" strokeWidth="1.5" /></svg>);
  }
  const lo = Math.min(...values), hi = Math.max(...values), span = hi - lo || 1;
  const flat = hi - lo < 1e-6;
  const pts = values.map((v, i) => [(i / (values.length - 1)) * W, flat ? H * 0.5 : 10 + (1 - (v - lo) / span) * (H - 24)]);
  const line = smooth(pts);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="spark" preserveAspectRatio="none">
      <defs><linearGradient id={`sg-${id}`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={color} stopOpacity=".28" /><stop offset="1" stopColor={color} stopOpacity="0" /></linearGradient></defs>
      <path d={`${line} L${W},${H} L0,${H} Z`} fill={`url(#sg-${id})`} />
      <path d={line} stroke={color} strokeWidth="1.8" fill="none" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

export function StackBars({ sessions }) {
  const W = 760, H = 330, L = 44, B = 44, T = 14, R = 10;
  const items = sessions.slice(-18);
  const plotH = H - B - T;
  const slot = (W - L - R) / Math.max(items.length, 18);
  const y = (p) => T + (1 - p) * plotH;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="bars" role="img" aria-label="Mood mix per session">
      {[0.2, 0.4, 0.6, 0.8].map((g) => (
        <g key={g}><line x1={L} x2={W - R} y1={y(g)} y2={y(g)} stroke="#eee7df" /><text x={L - 10} y={y(g) + 4} textAnchor="end" className="axis">{Math.round(g * 100)}%</text></g>
      ))}
      {items.map((s, i) => {
        const x = L + slot * i + slot / 2;
        let acc = 0;
        const segs = ["Sad", "Neutral", "Happy"].map((m) => {
          const h = Math.max(0, s.mean[m] || 0);
          const seg = { m, from: acc, to: acc + h };
          acc += h;
          return seg;
        });
        return (
          <g key={s.id}>
            {segs.map((g) => g.to - g.from > 0.02 && (
              <line key={g.m} x1={x} x2={x} y1={y(g.from) - 1.5} y2={y(g.to) + 1.5} stroke={TONE[g.m].c} strokeWidth="7" strokeLinecap="round">
                <title>{`${new Date(s.started_at).toLocaleString()} · ${LABEL[g.m]} ${Math.round((g.to - g.from) * 100)}%`}</title>
              </line>
            ))}
            <text transform={`translate(${x + 3},${H - B + 18}) rotate(-45)`} textAnchor="end" className="axis">
              {new Date(s.started_at).toLocaleDateString(undefined, { month: "short", day: "numeric" })}
            </text>
          </g>
        );
      })}
      {items.length === 0 && <text x={W / 2} y={H / 2} textAnchor="middle" className="axis">No sessions in this range yet</text>}
    </svg>
  );
}

export function Legend() {
  return (
    <div className="legend">
      {MOODS.map((m) => (<span key={m}><i style={{ background: TONE[m].c }} />{LABEL[m]}</span>))}
    </div>
  );
}

export function RangeSelect({ value, onChange, dark }) {
  return (
    <label className={dark ? "select onDark" : "select"}>
      <select value={value} onChange={(e) => onChange(e.target.value)} aria-label="Date range">
        <option value="7">Last 7 days</option><option value="30">Last 30 days</option><option value="all">All time</option>
      </select>
      <IconChevron />
    </label>
  );
}

/* ---------- dark side panel pieces ---------- */
const Ruler = () => (
  <svg viewBox="0 0 100 14" className="ruler" aria-hidden="true">
    {Array.from({ length: 11 }, (_, i) => (<line key={i} x1={i * 10 + 5} x2={i * 10 + 5} y1={i === 5 ? 0 : 5} y2="14" stroke={i === 5 ? "#e5484d" : "#3b3b3b"} strokeWidth={i === 5 ? 1.6 : 1} />))}
  </svg>
);
export const RulerTile = ({ label, value, unit, tone }) => (
  <div className={`rtile ${tone}`}>
    <Ruler />
    <div className="rlabel">{label}</div>
    <div className="rvalue">{value}<small> {unit}</small></div>
  </div>
);

export function verdict(v) {
  if (v == null) return null;
  return v > 0.35 ? "Warm-leaning" : v > -0.1 ? "Balanced" : "Tense-leaning";
}

export function MoodScale({ valence }) {
  const pos = valence == null ? null : Math.max(0, Math.min(1, (valence + 1) / 2)) * 100;
  const v = verdict(valence);
  return (
    <div className="scaleCard">
      <div className="scaleTop"><span>Expression balance</span></div>
      <div className="scaleRow">
        <span className="scaleVal">{valence == null ? "--" : valence.toFixed(2)}</span>
        {v && <span className={`vpill ${v === "Tense-leaning" ? "low" : ""}`}>{v}</span>}
      </div>
      <div className="gradBar">{pos != null && <i style={{ left: `${pos}%` }} />}</div>
      <div className="gradTicks"><span>Tense</span><span>Balanced</span><span>Warm</span></div>
    </div>
  );
}

export function Bust({ active }) {
  return (
    <svg viewBox="0 0 220 330" className="bust" aria-hidden="true">
      <path d="M26 330v-62c0-30 30-50 68-60h32c38 10 68 30 68 60v62z" fill="#f4f1ec" />
      <path d="M44 330V274c0-26 14-44 36-52l12 8v100z" fill="#e7a56a" opacity=".0" />
      <rect x="96" y="162" width="28" height="44" rx="12" fill="#e9cdb4" />
      <ellipse cx="110" cy="112" rx="42" ry="52" fill="#efd5bd" />
      <path d="M66 104c-4-40 22-62 46-62s52 18 44 64c-6-18-18-30-42-32-26 0-42 12-48 30z" fill="#1f1f22" />
      {[[110, 96, 74, 15], [110, 142, 62, 12], [110, 238, 84, 17]].map(([cx, cy, rx, ry], i) => (
        <ellipse key={i} cx={cx} cy={cy} rx={rx} ry={ry} fill="none" stroke="#e5484d" strokeWidth="2" opacity={active ? 1 : 0.45} />
      ))}
    </svg>
  );
}

export function Measure({ label, value, trend }) {
  return (
    <div className="mcard">
      <div className="mlabel">{label}</div>
      <div className="mvalue">{value == null ? "--" : Math.round(value * 100)}
        {trend ? <span className={trend > 0 ? "up" : "down"}><IconArrow up={trend > 0} /></span> : null}
      </div>
    </div>
  );
}
