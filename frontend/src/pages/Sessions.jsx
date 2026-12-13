import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { aggregate, inRange } from "../lib.js";
import MoodPanel from "../panel.jsx";
import { LABEL, MOODS, TONE } from "../theme.js";
import { Face, RangeSelect } from "../ui.jsx";
import Header from "./Header.jsx";

const when = (s) => new Date(s).toLocaleString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
const VIEWS = [["board", "Board"], ["table", "Table"], ["list", "List"]];
const title = (s) => s.label || "Free practice";

function Mix({ mean }) {
  return (
    <div className="stack3" title={MOODS.map((k) => `${LABEL[k]} ${Math.round((mean[k] || 0) * 100)}%`).join(" · ")}>
      {MOODS.map((k) => <div key={k} style={{ width: `${(mean[k] || 0) * 100}%`, background: TONE[k].c }} />)}
    </div>
  );
}

export default function Sessions({ data, range, setRange }) {
  const nav = useNavigate();
  const [view, setView] = useState("board");
  const sessions = inRange(data.sessions, range);
  const agg = aggregate(sessions);
  const open = (id) => nav(`/app/sessions/${id}`);

  const card = (s) => (
    <button key={s.id} className="kcard" onClick={() => open(s.id)}>
      <i className="kbar" style={{ background: TONE[s.dominant]?.c || "#bbb" }} />
      <div className="ktitle">{title(s)}</div>
      <div className="muted small">{when(s.started_at)}</div>
      <Mix mean={s.mean} />
      <div className="kmeta"><span>{s.seconds}s</span><span>{s.presence != null ? `${Math.round(s.presence * 100)}% in frame` : ""}</span></div>
    </button>
  );

  return (
    <div className="content">
      <div className="mainCol">
        <Header title="Sessions" sub={`${sessions.length} practice sessions`} right={<RangeSelect value={range} onChange={setRange} />} />
        <div className="pills">{VIEWS.map(([id, label]) => (<button key={id} className={view === id ? "pill on" : "pill"} onClick={() => setView(id)}>{label}</button>))}</div>

        {sessions.length === 0 && (
          <div className="card empty"><p>No sessions in this range yet.</p><button className="pillDark" onClick={() => nav("/app/practice")}>Start practice</button></div>
        )}

        {sessions.length > 0 && view === "board" && (
          <div className="columns">
            {MOODS.map((col) => {
              const items = sessions.filter((s) => s.dominant === col);
              return (
                <div key={col} className="column">
                  <div className="colHead"><Face mood={col} size={20} />Mostly {LABEL[col].toLowerCase()}<span className="count">{items.length}</span></div>
                  {items.map(card)}
                  {items.length === 0 && <div className="muted small colEmpty">Nothing here</div>}
                </div>
              );
            })}
          </div>
        )}

        {sessions.length > 0 && view === "table" && (
          <div className="card tableCard">
            <table className="table">
              <thead><tr><th>Question</th><th>Started</th><th>Length</th><th>Mostly</th><th>Mix</th><th>In frame</th></tr></thead>
              <tbody>
                {sessions.map((s) => (
                  <tr key={s.id} onClick={() => open(s.id)}>
                    <td>{title(s)}</td><td>{when(s.started_at)}</td><td>{s.seconds}s</td>
                    <td><span className="tag" style={{ background: TONE[s.dominant]?.tint, color: TONE[s.dominant]?.c }}>{s.dominant ? LABEL[s.dominant] : "n/a"}</span></td>
                    <td style={{ width: 140 }}><Mix mean={s.mean} /></td><td>{s.presence != null ? `${Math.round(s.presence * 100)}%` : "n/a"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {sessions.length > 0 && view === "list" && (
          <div className="listView">
            {sessions.map((s) => (
              <button key={s.id} className="row2" onClick={() => open(s.id)}>
                <Face mood={s.dominant || "Neutral"} size={22} /><span>{title(s)}</span><span className="grow" /><span className="muted small">{when(s.started_at)} · {s.seconds}s</span>
              </button>
            ))}
          </div>
        )}
      </div>

      <MoodPanel
        title="Expression Balance"
        tiles={[{ label: "Practice time", value: agg ? Math.round(agg.seconds / 60) : 0, unit: "min" }, { label: "Sessions", value: agg ? agg.count : 0, unit: "" }]}
        valence={agg ? agg.valence : null}
        mean={agg?.mean}
        sub="Across the sessions in this range"
        tag={null}
        active={!!agg}
      />
    </div>
  );
}
