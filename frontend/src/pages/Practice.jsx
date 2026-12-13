import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api, getToken, wsUrl } from "../api.js";
import { track } from "../analytics.js";
import { createSpeechTracker } from "../speechStats.js";
import { fmtClock } from "../lib.js";
import MoodPanel from "../panel.jsx";
import { ALL_PROMPTS, DURATIONS, PROMPTS } from "../prompts.js";
import { LABEL, TONE } from "../theme.js";
import { Face } from "../ui.jsx";
import Header from "./Header.jsx";

const MSG = {
  unauthorized: "Your session expired. Please log in again.",
  busy: "The server is busy right now. Please try again in a minute.",
  consent_required: "Consent is required before using the camera.",
  models_unavailable: "The analysis models are not installed on the server yet.",
  models_blocked: "The emotion models are switched off on this server by the licence check. The site owner needs to review the model licences (see README).",
};
const HINT = {
  no_face: "No face detected. Face the camera in good light.",
  too_small: "Move a little closer to the camera.",
  turned_away: "Face the camera straight on so the reading is reliable.",
  low_light: "Too dark. Turn on a light in front of you.",
  overexposed: "Too bright. Avoid a window or lamp shining into the camera.",
  blurry: "The picture is blurry. Hold still and check the lens is clean.",
};
const TIPS = ["Face a window or lamp so light falls on your face", "Put the camera at eye level and sit about an arm's length away", "Answer out loud, as you would in the real thing"];

export default function Practice({ data, reload }) {
  const nav = useNavigate();
  const navRef = useRef(nav); navRef.current = nav;
  const [params] = useSearchParams();
  const [prompt, setPrompt] = useState(params.get("prompt") ?? ALL_PROMPTS[0]);
  const [dur, setDur] = useState(90);
  const videoRef = useRef(null), canvasRef = useRef(null), wsRef = useRef(null), streamRef = useRef(null), timerRef = useRef(null);
  const histRef = useRef([]), sidRef = useRef(null), startRef = useRef(0), stopRef = useRef(null);
  const [state, setState] = useState("idle"); // idle | starting | live
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [elapsed, setElapsed] = useState(0);
  const [limitLeft, setLimitLeft] = useState(null);
  const [custom, setCustom] = useState({ prompts: [], limit: 5 });
  const [sets, setSets] = useState([]);
  const [newQ, setNewQ] = useState("");
  const [qErr, setQErr] = useState("");
  const [pace, setPace] = useState(false);
  const speechRef = useRef(null);
  const speechSupported = useRef(!!createSpeechTracker()).current;

  const loadQ = useCallback(async () => {
    api("/api/prompts").then(setCustom).catch(() => {});
    api("/api/coach/mine").then((m) => setSets(m.prompt_sets)).catch(() => {});
  }, []);
  useEffect(() => { loadQ(); }, [loadQ]);
  const addQ = async (e) => {
    e.preventDefault(); setQErr("");
    try { await api("/api/prompts", { method: "POST", body: { text: newQ } }); setNewQ(""); loadQ(); } catch (x) { setQErr(x.message); }
  };
  const delQ = async (id) => { await api(`/api/prompts/${id}`, { method: "DELETE" }); loadQ(); };

  const stop = useCallback((report = false) => {
    clearTimeout(timerRef.current);
    const ws = wsRef.current;
    wsRef.current = null;
    if (ws) { ws.onmessage = ws.onclose = ws.onerror = null; try { ws.close(); } catch { /* already closed */ } }
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    if (videoRef.current) videoRef.current.srcObject = null;
    histRef.current = [];
    const sid = sidRef.current; sidRef.current = null;
    const stats = speechRef.current?.stop(); speechRef.current = null;
    if (sid && stats && stats.words > 0) api(`/api/sessions/${sid}/speech`, { method: "POST", body: stats }).catch(() => {}); // totals only, never the text
    if (sid) track("Session finished", { custom: custom.prompts.some((p) => p.text === prompt) ? "yes" : "no", pace: stats ? "on" : "off" });
    setState("idle"); setResult(null); setElapsed(0);
    reload?.();
    if (report && sid) setTimeout(() => navRef.current(`/app/sessions/${sid}`), 800); // let the server finish saving
  }, [reload, custom.prompts, prompt]);
  stopRef.current = stop;
  useEffect(() => () => stopRef.current?.(false), []); // switch the camera off when leaving the page

  // practice timer
  useEffect(() => {
    if (state !== "live") return undefined;
    const id = setInterval(() => {
      const e = (performance.now() - startRef.current) / 1000;
      setElapsed(e);
      if (dur > 0 && e >= dur) stopRef.current?.(true);
    }, 250);
    return () => clearInterval(id);
  }, [state, dur]);

  const sendFrame = useCallback(() => {
    const ws = wsRef.current, video = videoRef.current, canvas = canvasRef.current;
    if (!ws || ws.readyState !== WebSocket.OPEN || !video || video.readyState < 2) { timerRef.current = setTimeout(sendFrame, 100); return; }
    canvas.width = 320;
    canvas.height = Math.round((320 * (video.videoHeight || 240)) / (video.videoWidth || 320));
    canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob((blob) => { if (blob && wsRef.current === ws && ws.readyState === WebSocket.OPEN) ws.send(blob); }, "image/jpeg", 0.6);
  }, []);

  const start = async () => {
    setError(""); setState("starting");
    try {
      streamRef.current = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480, facingMode: "user" }, audio: false });
    } catch {
      setError("Camera access was blocked. Allow camera permission in your browser and try again.");
      setState("idle");
      return;
    }
    videoRef.current.srcObject = streamRef.current;
    await videoRef.current.play().catch(() => {});
    const ws = new WebSocket(wsUrl());
    wsRef.current = ws;
    let gap = 250;
    ws.onopen = () => ws.send(JSON.stringify({ type: "auth", token: getToken(), label: prompt || undefined }));
    ws.onerror = () => { setError("Could not connect to the server."); stop(); };
    ws.onclose = (e) => {
      if (wsRef.current !== ws) return;
      if (e.code === 4429) { setError("You have used today's free camera time."); stop(); return; }
      stop(!!sidRef.current && elapsed > 3);
    };
    ws.onmessage = (ev) => {
      const m = JSON.parse(ev.data), t0 = performance.now();
      if (m.type === "ready") {
        gap = 1000 / Math.min(m.max_fps, 4);
        sidRef.current = m.session_id; startRef.current = performance.now();
        setLimitLeft(m.remaining_seconds); setState("live"); sendFrame();
        track("Practice started");
        if (pace) { speechRef.current = createSpeechTracker(); speechRef.current?.start(); }
      } else if (m.type === "error") {
        if (m.code === "frame_too_large") { timerRef.current = setTimeout(sendFrame, gap); return; }
        setError(MSG[m.code] || "Server error."); stop();
      } else if (m.type === "quota") {
        setError("You have used today's free camera time. Your last session is saved."); stop(true);
      } else {
        if (m.type === "result") {
          setResult(m);
          if (m.face) histRef.current = [...histRef.current.slice(-11), m.probs];
          if (m.remaining_seconds != null) setLimitLeft(m.remaining_seconds);
        }
        timerRef.current = setTimeout(sendFrame, Math.max(0, gap - (performance.now() - t0)));
      }
    };
  };

  const live = state === "live";
  const face = result?.face ? result : null;
  const box = face?.box, probs = face?.probs;
  const valence = probs ? probs.Happy - probs.Sad : null;
  const trends = {};
  if (probs && histRef.current.length >= 8) {
    const old = histRef.current[0];
    for (const k of ["Happy", "Neutral", "Sad"]) { const d = probs[k] - old[k]; trends[k] = d > 0.05 ? 1 : d < -0.05 ? -1 : 0; }
  }
  const used = data.usage ? Math.round(data.usage.used_seconds / 60) : 0;
  const limit = data.usage ? Math.round(data.usage.limit_seconds / 60) : 15;
  const clock = dur > 0 ? fmtClock(dur - elapsed) : fmtClock(elapsed);

  return (
    <div className="content">
      <div className="mainCol">
        <Header title="Practice" sub={live ? "Answer out loud. Your expression is being read live." : "Pick a question, then answer it on camera."}
          right={!live ? <button className="pillDark" onClick={start} disabled={state === "starting"}>{state === "starting" ? "Starting…" : "Start practice"}</button>
            : <button className="pillDark stopBtn" onClick={() => stop(true)}>Finish and see report</button>} />

        {!live ? (
          <>
          <section className="card setup">
            <label>Question
              <span className="select wide"><select value={prompt} onChange={(e) => setPrompt(e.target.value)} disabled={state === "starting"}>
                <option value="">Free practice (no question)</option>
                {custom.prompts.length > 0 && <optgroup label="My questions">{custom.prompts.map((p) => (<option key={`c${p.id}`} value={p.text}>{p.text}</option>))}</optgroup>}
                {sets.map((st) => (<optgroup key={`s${st.id}`} label={`${st.name} (from your coach)`}>{st.prompts.map((p) => (<option key={`${st.id}${p}`} value={p}>{p}</option>))}</optgroup>))}
                {PROMPTS.map((g) => (<optgroup key={g.group} label={g.group}>{g.items.map((p) => (<option key={p} value={p}>{p}</option>))}</optgroup>))}
              </select></span>
            </label>
            <div><div className="fieldLabel">Timer</div>
              <div className="pills">{DURATIONS.map(([v, l]) => (<button key={v} className={dur === v ? "pill on" : "pill"} onClick={() => setDur(v)} disabled={state === "starting"}>{l}</button>))}</div>
            </div>
            <label className="switch paceSwitch">
              <input type="checkbox" checked={pace} onChange={(e) => setPace(e.target.checked)} disabled={!speechSupported || state === "starting"} />
              <span><b>Track pace and filler words</b> {speechSupported ? <span className="muted small">Your browser's speech service transcribes your voice (in Chrome and Edge, Google processes the audio). We never receive audio or text, only word and filler counts. Browsers often drop "um" and "uh", so those counts run low.</span> : <span className="muted small">Not supported in this browser. Try Chrome, Edge or Safari.</span>}</span>
            </label>
            <ul className="tipList">{TIPS.map((t) => (<li key={t}>{t}</li>))}</ul>
          </section>
          <section className="card myQ">
            <h2 className="smallH">My questions <span className="muted small">{custom.prompts.length} of {custom.limit}</span></h2>
            {custom.prompts.map((p) => (<div key={p.id} className="linkRow"><span>{p.text}</span><span className="grow" /><button className="pill" onClick={() => setPrompt(p.text)}>Use</button><button className="pill danger" onClick={() => delQ(p.id)} aria-label={`Delete ${p.text}`}>Delete</button></div>))}
            <form className="row wrap" onSubmit={addQ}>
              <input className="input grow" placeholder="Add your own question, e.g. Why are you leaving your job?" value={newQ} onChange={(e) => setNewQ(e.target.value)} maxLength={200} aria-label="New question" />
              <button className="pillDark" disabled={newQ.trim().length < 5}>Add</button>
            </form>
            {qErr && <div className="error" role="alert">{qErr}</div>}
          </section>
          </>
        ) : (
          <section className="card promptBanner"><div className="muted small">{prompt ? "Your question" : "Free practice"}</div><div className="promptBig">{prompt || "Speak freely. Say whatever you want to rehearse."}</div></section>
        )}

        <section className="card camCard">
          <div className="videoWrap">
            <video ref={videoRef} playsInline muted className="video" />
            {live && <div className="timerChip">{dur > 0 ? "Time left " : "Elapsed "}{clock}</div>}
            {box && (
              <div className="faceBox" style={{ left: `${(1 - box[0] - box[2]) * 100}%`, top: `${box[1] * 100}%`, width: `${box[2] * 100}%`, height: `${box[3] * 100}%`, borderColor: TONE[face.label].c }}>
                <span style={{ background: TONE[face.label].tint, color: TONE[face.label].c }}><Face mood={face.label} size={16} /> {LABEL[face.label]}</span>
              </div>
            )}
            {!live && <div className="videoPlaceholder">{state === "starting" ? "Starting camera…" : "Camera is off"}</div>}
            {live && result && !result.face && <div className="videoHint">{HINT[result.reason] || HINT.no_face}</div>}
            {live && result && result.face && result.warning && <div className="videoHint">{HINT[result.warning]}</div>}
          </div>
          <canvas ref={canvasRef} hidden />
          {error && <div className="error" role="alert">{error}</div>}
          <div className="camMeta">
            <span className="datePill">{live && limitLeft != null ? `Daily time left ${fmtClock(limitLeft)}` : `Today ${used} of ${limit} min used`}</span>
            <span className="muted small">Expression only. Not a measure of confidence or ability.</span>
          </div>
        </section>
      </div>

      <MoodPanel
        title="Live Expression"
        control={live ? <span className="livePill">LIVE</span> : null}
        tiles={[
          { label: "Right now", value: face ? LABEL[face.label] : "--", unit: "" },
          { label: dur > 0 ? "Time left" : "Elapsed", value: live ? clock : "--", unit: "" },
        ]}
        valence={valence}
        mean={probs}
        trends={trends}
        sub={live ? (face ? "Updating several times a second" : "Waiting for a face") : "Start practice to see live estimates"}
        tag={face ? `Reads as ${LABEL[face.label].toLowerCase()}` : null}
        active={!!face}
      />
    </div>
  );
}
