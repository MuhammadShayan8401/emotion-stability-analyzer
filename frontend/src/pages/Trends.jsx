import { useMemo } from "react";
import { CategoryScale, Chart as ChartJS, Filler, Legend as CLegend, LineElement, LinearScale, PointElement, Tooltip } from "chart.js";
import { Line } from "react-chartjs-2";
import { aggregate, inRange } from "../lib.js";
import MoodPanel from "../panel.jsx";
import { LABEL, TONE } from "../theme.js";
import { RangeSelect } from "../ui.jsx";
import Header from "./Header.jsx";

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Filler, Tooltip, CLegend);

const pct = (v) => (v == null ? "" : Math.round(v * 100));
const csvCell = (v) => { const s = v == null ? "" : String(v); return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };

export function sessionsToCsv(sessions) {
  const head = ["date", "question", "seconds", "warm_pct", "composed_pct", "tense_pct", "in_frame_pct", "finish_vs_start", "words_per_min", "filler_words"];
  const rows = sessions.map((s) => [s.started_at, s.label || "Free practice", s.seconds, pct(s.mean.Happy), pct(s.mean.Neutral), pct(s.mean.Sad), pct(s.presence), s.arc ?? "", s.speech?.wpm ?? "", s.speech?.filler_total ?? ""]);
  return [head, ...rows].map((r) => r.map(csvCell).join(",")).join("\n");
}

export default function Trends({ data, range, setRange }) {
  const sessions = useMemo(() => inRange(data.sessions, range).slice().sort((a, b) => new Date(a.started_at) - new Date(b.started_at)), [data.sessions, range]);
  const agg = aggregate(sessions);
  const labels = sessions.map((s) => new Date(s.started_at).toLocaleDateString(undefined, { month: "short", day: "numeric" }));
  const withPace = sessions.filter((s) => s.speech?.wpm);

  const lineOpts = (suffix = "%", min, max) => ({
    responsive: true, maintainAspectRatio: false, interaction: { mode: "index", intersect: false },
    scales: { y: { min, max, ticks: { callback: (v) => `${v}${suffix}`, color: "#8a8278" }, grid: { color: "#eee7df" } }, x: { ticks: { maxTicksLimit: 8, color: "#8a8278" }, grid: { display: false } } },
    plugins: { legend: { display: false } },
  });
  const ds = (label, data, c) => ({ label, data, borderColor: c, backgroundColor: c, tension: 0.35, pointRadius: 3, borderWidth: 2 });

  // per-question comparison
  const byQ = useMemo(() => {
    const m = new Map();
    for (const s of sessions) {
      const k = s.label || "Free practice";
      const e = m.get(k) || { q: k, n: 0, warm: 0, tense: 0, last: 0 };
      e.n += 1; e.warm += s.mean.Happy; e.tense += s.mean.Sad; e.last = Math.max(e.last, new Date(s.started_at).getTime());
      m.set(k, e);
    }
    return [...m.values()].sort((a, b) => b.last - a.last);
  }, [sessions]);

  const download = () => {
    const url = URL.createObjectURL(new Blob([sessionsToCsv(sessions)], { type: "text/csv" }));
    Object.assign(document.createElement("a"), { href: url, download: "practice-sessions.csv" }).click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="content">
      <div className="mainCol">
        <Header title="Trends" sub="Are you getting steadier over time?" right={<span className="noPrint headBtns"><RangeSelect value={range} onChange={setRange} /><button className="pill" onClick={download} disabled={!sessions.length}>Export CSV</button><button className="pill" onClick={() => window.print()} disabled={!sessions.length}>Save as PDF</button></span>} />
        {sessions.length < 2 ? (
          <div className="card empty"><p>Trends appear after two or more practice sessions in this range.</p></div>
        ) : (
          <>
            <section className="card chartCard">
              <div className="cardHead"><h2>Warm share per session</h2></div>
              <div className="lineWrap"><Line data={{ labels, datasets: [ds("Warm", sessions.map((s) => Math.round(s.mean.Happy * 100)), TONE.Happy.c), ds("Tense", sessions.map((s) => Math.round(s.mean.Sad * 100)), TONE.Sad.c)] }} options={{ ...lineOpts("%", 0, 100), plugins: { legend: { position: "bottom", labels: { usePointStyle: true, boxWidth: 8 } } } }} /></div>
            </section>
            <div className="twoCol">
              <section className="card chartCard">
                <div className="cardHead"><h2>Face in frame</h2></div>
                <div className="lineWrap short"><Line data={{ labels, datasets: [ds("In frame", sessions.map((s) => (s.presence == null ? null : Math.round(s.presence * 100))), "#3f8f98")] }} options={lineOpts("%", 0, 100)} /></div>
              </section>
              <section className="card chartCard">
                <div className="cardHead"><h2>Speaking pace</h2></div>
                {withPace.length < 2 ? <p className="muted small">Turn on pace tracking in Practice to see words per minute here.</p>
                  : <div className="lineWrap short"><Line data={{ labels: withPace.map((s) => new Date(s.started_at).toLocaleDateString(undefined, { month: "short", day: "numeric" })), datasets: [ds("Words per minute", withPace.map((s) => s.speech.wpm), "#d98a2b")] }} options={lineOpts("", 0)} /></div>}
              </section>
            </div>
            <section className="card tableCard">
              <h2 className="smallH padL">By question</h2>
              <table className="table">
                <thead><tr><th>Question</th><th>Times</th><th>Avg warm</th><th>Avg tense</th></tr></thead>
                <tbody>{byQ.map((e) => (<tr key={e.q} className="noClick"><td>{e.q}</td><td>{e.n}</td><td>{Math.round((e.warm / e.n) * 100)}%</td><td>{Math.round((e.tense / e.n) * 100)}%</td></tr>))}</tbody>
              </table>
            </section>
          </>
        )}
        <p className="muted small">Expression estimates only. Differences between sessions can come from lighting and camera angle as much as from how you spoke.</p>
      </div>
      <MoodPanel
        title="Overall Balance"
        tiles={[{ label: "Sessions", value: agg ? agg.count : 0, unit: "" }, { label: "Practice time", value: agg ? Math.round(agg.seconds / 60) : 0, unit: "min" }]}
        valence={agg ? agg.valence : null} mean={agg?.mean} sub="Average across the range" tag={null} active={!!agg}
      />
    </div>
  );
}
