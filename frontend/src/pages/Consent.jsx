import { useState } from "react";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import { BRAND } from "../brand.js";
import { Link } from "react-router-dom";

export default function Consent() {
  const { refresh, logout } = useAuth();
  const [checked, setChecked] = useState(false);
  const [busy, setBusy] = useState(false);
  const accept = async () => {
    setBusy(true);
    try { await api("/api/me/consent", { method: "POST" }); await refresh(); } finally { setBusy(false); }
  };
  return (
    <div className="center">
      <div className="card consent">
        <h1>Before you start</h1>
        <p className="muted">{BRAND.name} needs your permission to analyse your camera feed and your writing.</p>
        <ul>
          <li><b>Only you are analysed.</b> Use it on yourself. Do not point the camera at other people without their consent, and never use it to assess others.</li>
          <li><b>Video is never stored.</b> Frames are sent to our server over an encrypted connection, analysed in memory and discarded immediately.</li>
          <li><b>We keep only numbers.</b> A few expression scores every couple of seconds, so you can see your report. Typed text is not stored, only the result.</li>
          <li><b>Voice is optional.</b> Pace and filler-word tracking is off unless you turn it on. If you do, your browser's speech service transcribes your voice (we never receive audio or text); we only get word and filler counts.</li>
          <li><b>It is an estimate.</b> The models read facial expression and word tone, not your real feelings, confidence or ability. They can be wrong.</li>
          <li><b>You are in control.</b> Export or delete everything, or withdraw consent, at any time in Account &amp; privacy. See our <Link to="/privacy" target="_blank">Privacy Policy</Link>.</li>
        </ul>
        <label className="check"><input type="checkbox" checked={checked} onChange={(e) => setChecked(e.target.checked)} />I understand and agree to analysis of my own camera feed and text for personal practice.</label>
        <div className="row"><button className="pillDark" disabled={!checked || busy} onClick={accept}>I agree, continue</button><button className="pill" onClick={logout}>Cancel</button></div>
      </div>
    </div>
  );
}
