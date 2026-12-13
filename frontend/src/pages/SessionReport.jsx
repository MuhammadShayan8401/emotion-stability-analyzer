import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { CategoryScale, Chart as ChartJS, Filler, Legend as CLegend, LineElement, LinearScale, PointElement, Tooltip } from "chart.js";
import { Line } from "react-chartjs-2";
import { api } from "../api.js";
import { coachTips, fmtClock } from "../lib.js";
import MoodPanel from "../panel.jsx";
import { LABEL, MOODS, TONE } from "../theme.js";
import { Face } from "../ui.jsx";
import Header from "./Header.jsx";

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Filler, Tooltip, CLegend);

const pct = (v) => (v == null ? "n/a" : `${Math.round(v * 100)}%`);
const signed = (v) => (v == null ? "n/a" : `${v > 0 ? "+" : ""}${Math.round(v * 100)}`);

export default function SessionReport({ reload }) {
  const { id } = useParams();
  const nav = useNavigate();
  const [s, setS] = useState(null);
  const [error, setError] = useState("");
  const [confirm, setConfirm] = useState(false);

  useEffect(() => {
    setS(null); setError("");
    api(`/api/sessions/${id}`).then(setS).catch((e) => setError(e.status === 404 ? "This session was not found. It may have been deleted." : e.message));
  }, [id]);

  const chart = useMemo(() => {
    if (!s) return null;
    return {
      data: {
        labels: s.timeline.map((p) => fmtClock(p.t)),
        datasets: MOODS.map((m) => ({
          label: LABEL[m], data: s.timeline.map((p) => Math.round(p[m] * 100)),
          borderColor: TONE[m].c, backgroundColor: TONE[m].c, tension: 0.35, pointRadius: 0, borderWidth: 2, fill: false,
        })),
      },
      options: {
        responsive: true, maintainAspectRatio: false, interaction: { mode: "index", intersect: false },
        scales: { y: { min: 0, max: 100, ticks: { callback: (v) => `${v}%`, color: "#8a8278" }, grid: { color: "#eee7df" } }, x: { ticks: { maxTicksLimit: 8, color: "#8a8278" }, grid: { display: false } } },
        plugins: { legend: { position: "bottom", labels: { usePointStyle: true, boxWidth: 8 } } },
      },
    };
  }, [s]);

  const remove = async () => {
    await api(`/api/sessions/${id}`, { method: "DELETE" });
    reload?.();
    nav("/app/sessions");
  };

  if (error) return (<div className="content"><div className="mainCol"><Header title="Session report" sub="" /><div className="card empty"><p>{error}</p><Link className="pillDark" to="/app/sessions">Back to sessions</Link></div></div></div>);
  if (!s) return <div className="center muted">Loading report…</div>;

  const tips = coachTips(s);
  const started = new Date(s.started_at).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
  const kpis = [
    ["On camera", pct(s.presence), "of the time your face was in view"],
    ["Warm share", pct(s.mean.Happy), "of the time your expression read as warm"],
    ["Finish vs start", s.arc == null ? "n/a" : signed(s.arc), s.arc == null ? "needs a longer session" : "points, last third vs first third"],
    ["Variability", s.variability.toFixed(2), "how much your expression moved"],
  ];

  return (
    <div className="content">
      <div className="mainCol">
        <Header title={s.label || "Free practice"} sub={`${started} · ${fmtClock(s.seconds)} long`}
          right={<span className="headBtns noPrint"><button className="pill" onClick={() => window.print()}>Save as PDF</button><button className="pillDark" onClick={() => nav(`/app/practice${s.label ? `?prompt=${encodeURIComponent(s.label)}` : ""}`)}>Practise again</button></span>} />

        <div className="kpiRow">
          {kpis.map(([k, v, d]) => (<section key={k} className="card kpi"><div className="muted small">{k}</div><div className="kpiVal">{v}</div><div className="muted small">{d}</div></section>))}
        </div>

        <section className="card chartCard">
          <div className="cardHead"><h2>Expression over time</h2></div>
          {s.timeline.length < 2 ? <p className="muted">Not enough data in this session to draw a timeline. Try at least 30 seconds.</p>
            : <div className="lineWrap"><Line data={chart.data} options={chart.options} /></div>}
        </section>

        {s.speech && (
          <section className="card speechCard">
            <h2 className="smallH">Pace and filler words</h2>
            <div className="speechRow">
              <div><div className="kpiVal">{s.speech.wpm ?? "n/a"}</div><div className="muted small">words per minute</div></div>
              <div><div className="kpiVal">{s.speech.filler_per_100_words}</div><div className="muted small">filler words per 100 words</div></div>
              <div><div className="kpiVal">{s.speech.words}</div><div className="muted small">words in {fmtClock(s.speech.speech_seconds)}</div></div>
            </div>
            {Object.keys(s.speech.fillers).length > 0 && <div className="chips">{Object.entries(s.speech.fillers).sort((a, b) => b[1] - a[1]).map(([k, v]) => (<span key={k} className="chip">{k} × {v}</span>))}</div>}
            <p className="muted small">Counted by your browser's speech recognition, so it can miss words and usually leaves out "um" and "uh". Use it as a trend.</p>
          </section>
        )}

        <div className="twoCol">
          <section className="card">
            <h2 className="smallH">Moments to review</h2>
            {s.moments.length === 0 ? <p className="muted small">No sustained tense stretches. Nice and steady.</p> : (
              <ul className="moments">
                {s.moments.map((m, i) => (<li key={i}><Face mood="Sad" size={20} /><b>{fmtClock(m.start)} to {fmtClock(m.end)}</b><span className="muted small">looked tense</span></li>))}
              </ul>
            )}
          </section>
          <section className="card">
            <h2 className="smallH">Coach notes</h2>
            <ul className="tips">{tips.map((t) => (<li key={t}>{t}</li>))}</ul>
          </section>
        </div>

        <p className="muted small note">These notes come from facial expression only. They are an estimate, not a measure of how you felt, how confident you were or how good your answer was.</p>

        <div className="dangerRow noPrint">
          {!confirm ? <button className="pill" onClick={() => setConfirm(true)}>Delete this session</button> : (
            <><span className="small">Delete this report permanently?</span><button className="pill danger" onClick={remove}>Yes, delete</button><button className="pill" onClick={() => setConfirm(false)}>Cancel</button></>
          )}
        </div>
      </div>

      <MoodPanel
        title="Session Balance"
        tiles={[{ label: "Length", value: fmtClock(s.seconds), unit: "" }, { label: "Mostly", value: s.dominant ? LABEL[s.dominant] : "--", unit: "" }]}
        valence={s.timeline.length ? s.valence_mean : null}
        mean={s.mean}
        sub="Average over this session"
        tag={s.dominant ? `Mostly ${LABEL[s.dominant].toLowerCase()}` : null}
        active={s.timeline.length > 0}
      />
    </div>
  );
}
