import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import { fmtClock } from "../lib.js";
import { LABEL, TONE } from "../theme.js";
import { Face } from "../ui.jsx";
import Header from "./Header.jsx";

const when = (s) => new Date(s).toLocaleDateString(undefined, { month: "short", day: "numeric" });

function LearnerSide({ mine, reload }) {
  const [code, setCode] = useState("");
  const [err, setErr] = useState("");
  const join = async (e) => {
    e.preventDefault(); setErr("");
    try { await api("/api/coach/join", { method: "POST", body: { code } }); setCode(""); reload(); } catch (x) { setErr(x.message); }
  };
  const share = async (id, v) => { await api(`/api/coach/links/${id}/share`, { method: "POST", body: { share: v } }); reload(); };
  const leave = async (id) => { await api(`/api/coach/links/${id}`, { method: "DELETE" }); reload(); };
  return (
    <section className="card block">
      <h2 className="smallH">My coaches</h2>
      <p className="muted small">Join a coach with their invite code. Nothing is shared until you switch it on, and you can switch it off or leave at any time. A coach only sees summaries (expression mix, length, presence), never video or audio.</p>
      {mine.coaches.map((c) => (
        <div key={c.id} className="linkRow">
          <b>{c.coach_email}</b>
          <label className="switch"><input type="checkbox" checked={c.share} onChange={(e) => share(c.id, e.target.checked)} /><span>{c.share ? "Sharing session summaries" : "Not sharing"}</span></label>
          <button className="pill danger" onClick={() => leave(c.id)}>Leave</button>
        </div>
      ))}
      <form className="row wrap" onSubmit={join}>
        <input className="input" placeholder="Invite code" value={code} onChange={(e) => setCode(e.target.value)} aria-label="Invite code" />
        <button className="pillDark" disabled={code.trim().length < 6}>Join coach</button>
      </form>
      {err && <div className="error" role="alert">{err}</div>}
    </section>
  );
}

function CoachSide() {
  const [learners, setLearners] = useState({ learners: [], limit: 10 });
  const [sets, setSets] = useState([]);
  const [open, setOpen] = useState(null); // link id
  const [rows, setRows] = useState(null);
  const [rowsErr, setRowsErr] = useState("");
  const [name, setName] = useState("");
  const [text, setText] = useState("");
  const [err, setErr] = useState("");
  const load = useCallback(async () => {
    setLearners(await api("/api/coach/learners"));
    setSets(await api("/api/coach/prompt-sets"));
  }, []);
  useEffect(() => { load().catch((e) => setErr(e.message)); }, [load]);

  const invite = async () => { setErr(""); try { await api("/api/coach/invites", { method: "POST" }); load(); } catch (e) { setErr(e.message); } };
  const remove = async (id) => { await api(`/api/coach/links/${id}`, { method: "DELETE" }); if (open === id) setOpen(null); load(); };
  const view = async (id) => {
    setOpen(id); setRows(null); setRowsErr("");
    try { setRows(await api(`/api/coach/learners/${id}/sessions`)); } catch (e) { setRowsErr(e.message); }
  };
  const addSet = async (e) => {
    e.preventDefault(); setErr("");
    const prompts = text.split("\n").map((x) => x.trim()).filter(Boolean);
    try { await api("/api/coach/prompt-sets", { method: "POST", body: { name, prompts } }); setName(""); setText(""); load(); } catch (x) { setErr(x.message); }
  };
  const delSet = async (id) => { await api(`/api/coach/prompt-sets/${id}`, { method: "DELETE" }); load(); };

  return (
    <>
      <section className="card block">
        <div className="cardHead"><h2 className="smallH">My learners ({learners.learners.length} of {learners.limit})</h2><button className="pillDark" onClick={invite}>New invite code</button></div>
        <p className="muted small">Share an invite code with a learner. You can see a learner's session summaries only while they have sharing switched on. Use this to start conversations in your sessions, not to rank or screen people.</p>
        {learners.learners.length === 0 && <p className="muted">No learners yet.</p>}
        {learners.learners.map((l) => (
          <div key={l.id} className="linkRow">
            {l.joined ? <b>{l.email}</b> : <span>Waiting for learner · code <code>{l.code}</code></span>}
            {l.joined && <span className={l.shared ? "tag okTag" : "tag"}>{l.shared ? "Sharing" : "Not sharing"}</span>}
            <span className="grow" />
            {l.joined && <button className="pill" onClick={() => view(l.id)} disabled={!l.shared}>View sessions</button>}
            <button className="pill danger" onClick={() => remove(l.id)}>Remove</button>
          </div>
        ))}
        {open && (
          <div className="subTable">
            {rowsErr && <div className="error">{rowsErr}</div>}
            {rows && rows.length === 0 && <p className="muted small">No sessions yet.</p>}
            {rows && rows.length > 0 && (
              <table className="table"><thead><tr><th>Date</th><th>Question</th><th>Length</th><th>Mostly</th><th>In frame</th></tr></thead>
                <tbody>{rows.map((r) => (<tr key={r.id} className="noClick"><td>{when(r.started_at)}</td><td>{r.label || "Free practice"}</td><td>{fmtClock(r.seconds)}</td><td>{r.dominant ? <span className="tag" style={{ background: TONE[r.dominant].tint, color: TONE[r.dominant].c }}><Face mood={r.dominant} size={14} /> {LABEL[r.dominant]}</span> : "n/a"}</td><td>{r.presence != null ? `${Math.round(r.presence * 100)}%` : "n/a"}</td></tr>))}</tbody></table>
            )}
          </div>
        )}
      </section>
      <section className="card block">
        <h2 className="smallH">Shared question sets</h2>
        <p className="muted small">Your learners see these in Practice.</p>
        {sets.map((s) => (<div key={s.id} className="linkRow"><div><b>{s.name}</b><div className="muted small">{s.prompts.length} questions</div></div><span className="grow" /><button className="pill danger" onClick={() => delSet(s.id)}>Delete</button></div>))}
        <form className="setForm" onSubmit={addSet}>
          <input className="input" placeholder="Set name, e.g. Behavioural questions" value={name} onChange={(e) => setName(e.target.value)} maxLength={80} aria-label="Set name" />
          <textarea className="input area" rows={4} placeholder={"One question per line\nTell me about a time you led a team\nWhy do you want this role?"} value={text} onChange={(e) => setText(e.target.value)} aria-label="Questions, one per line" />
          <div className="row"><button className="pillDark" disabled={name.trim().length < 2 || !text.trim()}>Add question set</button></div>
        </form>
      </section>
      {err && <div className="error" role="alert">{err}</div>}
    </>
  );
}

export default function Coach() {
  const { me } = useAuth();
  const [mine, setMine] = useState({ coaches: [], prompt_sets: [] });
  const reload = useCallback(() => api("/api/coach/mine").then(setMine).catch(() => {}), []);
  useEffect(() => { reload(); }, [reload]);
  const isCoach = me.plan === "coach";
  return (
    <div className="content single">
      <div className="mainCol">
        <Header title="Coach" sub={isCoach ? "Invite learners and share question sets" : "Practise with a coach, on your terms"} />
        <LearnerSide mine={mine} reload={reload} />
        {mine.prompt_sets.length > 0 && (
          <section className="card block"><h2 className="smallH">Question sets from your coaches</h2>
            {mine.prompt_sets.map((s) => (<div key={s.id}><b>{s.name}</b> <span className="muted small">from {s.coach_email}</span><ul className="tipList">{s.prompts.map((p) => (<li key={p}>{p}</li>))}</ul></div>))}
          </section>
        )}
        {isCoach ? <CoachSide /> : (
          <section className="card block"><h2 className="smallH">Are you a coach or trainer?</h2><p className="muted">The Coach plan lets you invite up to 10 learners and share question sets. It is not open for sign-up yet: <a href="/#pricing">join the waitlist</a> or <a href="/contact">contact us</a>.</p></section>
        )}
      </div>
    </div>
  );
}
