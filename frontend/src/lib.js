import { LABEL, MOODS } from "./theme.js";
const DAY = 864e5;

export function inRange(sessions, range) {
  if (range === "all") return sessions;
  const cut = Date.now() - Number(range) * DAY;
  return sessions.filter((s) => new Date(s.started_at).getTime() >= cut);
}

export function aggregate(sessions) {
  if (!sessions.length) return null;
  let tot = 0, val = 0, seconds = 0;
  const mean = { Happy: 0, Neutral: 0, Sad: 0 };
  for (const s of sessions) {
    const w = Math.max(s.seconds, 1);
    tot += w; val += s.valence_mean * w; seconds += s.seconds;
    for (const m of MOODS) mean[m] += (s.mean[m] || 0) * w;
  }
  for (const m of MOODS) mean[m] /= tot;
  return { mean, valence: val / tot, seconds, count: sessions.length };
}

/** +1 rising, -1 falling, 0 steady: compares the later half of the series with the earlier half */
export function trendOf(values) {
  if (values.length < 4) return 0;
  const h = Math.floor(values.length / 2);
  const avg = (a) => a.reduce((x, y) => x + y, 0) / a.length;
  const d = avg(values.slice(h)) - avg(values.slice(0, h));
  return d > 0.04 ? 1 : d < -0.04 ? -1 : 0;
}
export const TREND_TEXT = { 1: "Rising", 0: "Steady", "-1": "Falling" };

export function ago(iso) {
  if (!iso) return "never";
  const m = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (m < 1) return "just now";
  if (m < 60) return `${m} min ago`;
  const h = Math.round(m / 60);
  if (h < 48) return `${h} hour${h === 1 ? "" : "s"} ago`;
  return `${Math.round(h / 24)} days ago`;
}
export const fmtDate = (d = new Date()) => d.toLocaleDateString(undefined, { month: "long", day: "numeric", year: "numeric" });

export const fmtClock = (sec) => `${Math.floor(Math.max(0, sec) / 60)}:${String(Math.round(Math.max(0, sec)) % 60).padStart(2, "0")}`;

/** The 7 days ending today, each flagged true when at least one session was run that day. */
export function lastSevenDays(sessions) {
  const days = [];
  for (let i = 6; i >= 0; i--) {
    const d = new Date(); d.setHours(0, 0, 0, 0); d.setDate(d.getDate() - i);
    const next = new Date(d); next.setDate(d.getDate() + 1);
    days.push({ date: d, done: sessions.some((s) => { const t = new Date(s.started_at); return t >= d && t < next; }) });
  }
  return days;
}

/** Rule-based coaching notes from one session report. Deliberately modest: expression is all we measure. */
export function coachTips(s) {
  const tips = [];
  if (!s || s.seconds < 8) return ["This session was very short. Aim for at least 30 seconds to get a useful report."];
  if (s.presence != null && s.presence < 0.8) tips.push(`Your face was out of frame about ${Math.round((1 - s.presence) * 100)}% of the time. Raise the camera to eye level and keep your face centred.`);
  if (s.moments?.length) {
    const m = s.moments[0];
    tips.push(`Your expression looked tense between ${fmtClock(m.start)} and ${fmtClock(m.end)}. Replay what you were saying then, and rehearse that part slowly.`);
  }
  if (s.arc != null && s.arc < -0.15) tips.push("You finished more tense than you started. Practise your closing line, then end with a calm pause.");
  if (s.arc != null && s.arc > 0.15) tips.push("You finished warmer than you started. Try bringing that ease to your opening sentence.");
  if (s.variability < 0.08) tips.push("Your expression stayed very even. A little more variation on key points can make answers feel more engaged.");
  if (s.variability > 0.35) tips.push("Your expression shifted a lot. Slow down and pause between points to stay steady.");
  if ((s.mean?.Happy ?? 0) < 0.15 && (s.mean?.Neutral ?? 0) > 0.6) tips.push("You were mostly composed. A natural smile when you greet and when you close can add warmth.");
  const sp = s.speech;
  if (sp?.wpm) {
    if (sp.wpm > 170) tips.push(`You spoke at about ${sp.wpm} words a minute, which is fast. Pause at the end of each point and breathe.`);
    else if (sp.wpm < 100) tips.push(`You spoke at about ${sp.wpm} words a minute, which is slow. If it was not deliberate, tighten your answer and keep the energy up.`);
    else tips.push(`Your pace was about ${sp.wpm} words a minute, a comfortable range for most listeners.`);
  }
  if (sp && sp.filler_per_100_words >= 4) tips.push(`About ${sp.filler_per_100_words} filler words per 100 words (${Object.entries(sp.fillers).sort((a, b) => b[1] - a[1]).slice(0, 2).map(([k]) => `"${k}"`).join(", ")}). Replace them with a short silent pause.`);
  if (!tips.length) tips.push("A steady, balanced session. Repeat the same prompt tomorrow to see if you can beat it.");
  return tips;
}
export { LABEL };
