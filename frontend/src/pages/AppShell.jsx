import { useCallback, useEffect, useState } from "react";
import { NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import { IconCalendar, IconChart, IconCamera, IconChat, IconGrid, IconLogout, IconShield, IconUsers, Logo } from "../icons.jsx";
import Account from "./Account.jsx";
import Checkin from "./Checkin.jsx";
import Coach from "./Coach.jsx";
import Consent from "./Consent.jsx";
import Overview from "./Overview.jsx";
import Practice from "./Practice.jsx";
import SessionReport from "./SessionReport.jsx";
import Sessions from "./Sessions.jsx";
import Trends from "./Trends.jsx";

const NAV = [
  ["/app", "Overview", IconGrid, true],
  ["/app/practice", "Practice", IconCamera],
  ["/app/answers", "Answer tone", IconChat],
  ["/app/sessions", "Sessions", IconCalendar],
  ["/app/trends", "Trends", IconChart],
  ["/app/coach", "Coach", IconUsers],
  ["/app/account", "Account & privacy", IconShield],
];

export default function AppShell() {
  const { me, loading, logout } = useAuth();
  const { pathname } = useLocation();
  const [range, setRange] = useState("30");
  const [data, setData] = useState({ sessions: [], checkins: [], usage: null });

  const reload = useCallback(async () => {
    const [sessions, checkins, usage] = await Promise.all([
      api("/api/sessions?limit=100").catch(() => []),
      api("/api/checkins?limit=50").catch(() => []),
      api("/api/usage").catch(() => null),
    ]);
    setData({ sessions, checkins, usage });
  }, []);
  useEffect(() => { if (me?.consented) reload(); }, [me?.consented, pathname, reload]);

  if (loading) return <div className="center muted">Loading…</div>;
  if (!me) return <Navigate to="/login" replace />;
  if (!me.consented) return <Consent />;

  const shared = { data, range, setRange, reload };
  return (
    <div className="app">
      <nav className="rail" aria-label="App">
        <NavLink to="/" className="logo" aria-label="Home"><Logo /></NavLink>
        {NAV.map(([to, label, Icon, end]) => (
          <NavLink key={to} to={to} end={end} className={({ isActive }) => (isActive ? "railBtn active" : "railBtn")} aria-label={label} title={label}><Icon /></NavLink>
        ))}
        <span className="grow" />
        <button className="railBtn" onClick={logout} aria-label="Sign out" title="Sign out"><IconLogout /></button>
      </nav>
      <div className="stage">
        <Routes>
          <Route index element={<Overview {...shared} />} />
          <Route path="practice" element={<Practice {...shared} />} />
          <Route path="answers" element={<Checkin {...shared} />} />
          <Route path="sessions" element={<Sessions {...shared} />} />
          <Route path="sessions/:id" element={<SessionReport {...shared} />} />
          <Route path="trends" element={<Trends {...shared} />} />
          <Route path="coach" element={<Coach {...shared} />} />
          <Route path="account" element={<Account {...shared} />} />
          <Route path="*" element={<Navigate to="/app" replace />} />
        </Routes>
      </div>
    </div>
  );
}
