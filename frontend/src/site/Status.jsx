import { useEffect, useState } from "react";
import { api } from "../api.js";

const NAMES = { database: "Database", face_model: "Face analysis model", text_model: "Answer tone model" };

export default function Status() {
  const [h, setH] = useState(null);
  const [err, setErr] = useState("");
  const load = () => api("/api/health").then((d) => { setH(d); setErr(""); }).catch((e) => { setH(null); setErr(e.message); });
  useEffect(() => { load(); const id = setInterval(load, 30000); return () => clearInterval(id); }, []);
  const up = h?.status === "ok";
  return (
    <article className="page">
      <h1>Service status</h1>
      <div className={`statusBanner ${err ? "down" : up ? "up" : "warn"}`} role="status">
        {err ? "We cannot reach the service right now" : !h ? "Checking…" : up ? "All systems working" : "Some parts are degraded"}
      </div>
      {h && (
        <div className="card statusList">
          {Object.entries(h.components).map(([k, ok]) => (<div key={k} className="statusRow"><span>{NAMES[k] || k}</span><span className={ok ? "dot up" : "dot down"}>{ok ? "Working" : "Unavailable"}</span></div>))}
          <div className="statusRow muted small"><span>Running for</span><span>{Math.max(1, Math.round(h.uptime_seconds / 60))} min</span></div>
        </div>
      )}
      {err && <p className="muted">{err}</p>}
      <p className="muted small">Checked automatically every 30 seconds. If something looks wrong, tell us on the <a href="/contact">contact page</a>.</p>
    </article>
  );
}
