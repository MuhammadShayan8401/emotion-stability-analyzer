import { useNavigate } from "react-router-dom";
import { aggregate, ago, fmtDate, inRange, lastSevenDays, trendOf, TREND_TEXT } from "../lib.js";
import MoodPanel from "../panel.jsx";
import { promptOfDay } from "../prompts.js";
import { LABEL, MOODS, TONE } from "../theme.js";
import { IconCheck } from "../icons.jsx";
import { Legend, RangeSelect, Spark, StackBars, Tile } from "../ui.jsx";
import Header from "./Header.jsx";

export default function Overview({ data, range, setRange }) {
  const nav = useNavigate();
  const sessions = inRange(data.sessions, range).slice().reverse(); // oldest first
  const agg = aggregate(sessions);
  const last = data.sessions[0];
  const trends = Object.fromEntries(MOODS.map((m) => [m, trendOf(sessions.map((s) => s.mean[m] || 0))]));
  const week = lastSevenDays(data.sessions);
  const doneDays = week.filter((d) => d.done).length;
  const todayPrompt = promptOfDay();

  return (
    <div className="content">
      <div className="mainCol">
        <Header title="Overview" sub={fmtDate()} right={<button className="pillDark" onClick={() => nav("/app/practice")}>Start practice</button>} />

        {data.sessions.length === 0 && (
          <section className="card welcome">
            <div><h2>Welcome. Let's do your first answer.</h2><p className="muted">Pick a question, answer it on camera for a minute, and get your first report. It takes about two minutes.</p></div>
            <button className="pillDark" onClick={() => nav("/app/practice")}>Start your first practice</button>
          </section>
        )}

        <div className="statRow">
          {MOODS.map((m) => {
            const v = agg ? Math.round(agg.mean[m] * 100) : null;
            return (
              <section key={m} className="card stat">
                <div className="statTop"><Tile mood={m} /><span className="statName">{LABEL[m]}</span></div>
                <div className="statVal">{v ?? "--"}<small> % avg</small></div>
                <span className="tag" style={{ background: TONE[m].tint, color: TONE[m].c }}>{agg ? TREND_TEXT[trends[m]] : "No data yet"}</span>
                <Spark values={sessions.map((s) => s.mean[m] || 0)} color={TONE[m].c} id={m} />
              </section>
            );
          })}
        </div>

        <section className="card chartCard">
          <div className="cardHead"><h2>Expression mix per session</h2><RangeSelect value={range} onChange={setRange} /></div>
          <StackBars sessions={sessions} />
          <Legend />
        </section>

        <div className="twoCol">
          <section className="card">
            <h2 className="smallH">This week</h2>
            <div className="week">
              {week.map((d, i) => (
                <div key={i} className={d.done ? "day done" : "day"}>
                  <span className="dayDot">{d.done ? <IconCheck /> : null}</span>
                  <span className="small muted">{d.date.toLocaleDateString(undefined, { weekday: "short" }).slice(0, 2)}</span>
                </div>
              ))}
            </div>
            <p className="muted small">{doneDays === 0 ? "No practice yet this week." : `You practised on ${doneDays} of the last 7 days.`}</p>
          </section>
          <section className="card promptCard">
            <h2 className="smallH">Prompt of the day</h2>
            <p className="promptText">"{todayPrompt}"</p>
            <button className="pillDark" onClick={() => nav(`/app/practice?prompt=${encodeURIComponent(todayPrompt)}`)}>Try it</button>
          </section>
        </div>
      </div>

      <MoodPanel
        title="Expression Balance"
        control={<RangeSelect value={range} onChange={setRange} dark />}
        tiles={[
          { label: "Practice time", value: agg ? Math.round(agg.seconds / 60) : 0, unit: "min" },
          { label: "Sessions", value: agg ? agg.count : 0, unit: "" },
        ]}
        valence={agg ? agg.valence : null}
        mean={agg?.mean}
        trends={trends}
        sub={last ? `Last practice ${ago(last.started_at)}` : "No sessions yet"}
        tag={agg ? `Mostly ${LABEL[MOODS.reduce((a, b) => (agg.mean[a] >= agg.mean[b] ? a : b))].toLowerCase()}` : null}
        active={!!agg}
      />
    </div>
  );
}
