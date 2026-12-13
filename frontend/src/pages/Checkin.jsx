import { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import MoodPanel from "../panel.jsx";
import { LABEL, MOODS, TONE } from "../theme.js";
import { Face } from "../ui.jsx";
import { IconSend } from "../icons.jsx";
import { ago } from "../lib.js";
import Header from "./Header.jsx";

export default function Checkin({ data, reload }) {
  const [text, setText] = useState("");
  const [thread, setThread] = useState([]); // lives only in this tab; text is never stored
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const endRef = useRef(null);
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" }); }, [thread, busy]);

  const send = async (e) => {
    e?.preventDefault();
    const t = text.trim();
    if (!t || busy) return;
    setError(""); setThread((x) => [...x, { role: "user", text: t }]); setText(""); setBusy(true);
    try {
      const res = await api("/api/text/analyze", { method: "POST", body: { text: t } });
      setThread((x) => [...x, { role: "bot", res }]);
      reload?.();
    } catch (err) { setError(err.message); } finally { setBusy(false); }
  };

  const lastRes = [...thread].reverse().find((m) => m.role === "bot")?.res;
  const p = lastRes?.probabilities;
  const mean = p ? { Happy: p.Happy, Neutral: p.Neutral, Sad: p.Sad } : null;

  return (
    <div className="content">
      <div className="mainCol chatCol">
        <Header title="Answer tone" sub="Type or paste a practice answer. We read the tone of the words. Your text is analysed and not saved." />
        <section className="card chat">
          <div className="chatBody">
            {thread.length === 0 && <p className="muted">Paste an answer you have written, or type how you would say it. Try your "tell me about yourself".</p>}
            {thread.map((m, i) => m.role === "user" ? (
              <div key={i} className="bubble user">{m.text}</div>
            ) : (
              <div key={i} className="bubble bot">
                <div className="botHead"><span className="tile sm" style={{ background: TONE[m.res.label].tint }}><Face mood={m.res.label} size={22} /></span><b>{LABEL[m.res.label]}</b></div>
                {MOODS.map((k) => (
                  <div key={k} className="bar2"><span>{LABEL[k]}</span><div className="track"><div style={{ width: `${(m.res.probabilities[k] || 0) * 100}%`, background: TONE[k].c }} /></div><span className="small">{Math.round((m.res.probabilities[k] || 0) * 100)}%</span></div>
                ))}
                {m.res.top_emotions && (
                  <div className="chips">{m.res.top_emotions.map((t) => (<span key={t.label} className="chip">{t.label} {Math.round(t.score * 100)}%</span>))}</div>
                )}
                <p className="muted small">{m.res.note}</p>
              </div>
            ))}
            {busy && <div className="bubble bot muted">Analysing…</div>}
            {error && <div className="error" role="alert">{error}</div>}
            <div ref={endRef} />
          </div>
          <form className="composer" onSubmit={send}>
            <textarea rows={2} maxLength={2000} value={text} placeholder="Type your answer here" onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) send(e); }} />
            <div className="composerRow"><span className="muted small">{text.length}/2000</span><button className="send" disabled={busy || !text.trim()} aria-label="Send"><IconSend /></button></div>
          </form>
        </section>
      </div>
      <MoodPanel
        title="Answer Tone"
        tiles={[{ label: "Answers checked", value: data.checkins.length, unit: "" }, { label: "Last result", value: lastRes ? LABEL[lastRes.label] : (data.checkins[0] ? LABEL[data.checkins[0].label] : "--"), unit: "" }]}
        valence={p ? p.Happy - p.Sad : null}
        mean={mean}
        sub={data.checkins[0] ? `Last check ${ago(data.checkins[0].created_at)}` : "No answers checked yet"}
        tag={lastRes ? `Reads as ${LABEL[lastRes.label].toLowerCase()}` : null}
        active={!!p}
      />
    </div>
  );
}
