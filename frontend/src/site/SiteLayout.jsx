import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { BRAND } from "../brand.js";
import { useAuth } from "../auth.jsx";
import { IconClose, IconMenu, Logo } from "../icons.jsx";
import { Rich } from "./rich.jsx";

export default function SiteLayout() {
  const { me } = useAuth();
  const [open, setOpen] = useState(false);
  const { pathname, hash } = useLocation();

  useEffect(() => {
    setOpen(false);
    if (hash) setTimeout(() => document.getElementById(hash.slice(1))?.scrollIntoView({ behavior: "smooth" }), 50);
    else window.scrollTo(0, 0);
  }, [pathname, hash]);

  const links = [["/#how", "How it works"], ["/#pricing", "Pricing"], ["/about", "About"]];
  return (
    <div className="site">
      <header className="nav">
        <Link to="/" className="brand" aria-label={`${BRAND.name} home`}><Logo /><span>{BRAND.name}</span></Link>
        <nav className={open ? "navLinks open" : "navLinks"} aria-label="Primary">
          {links.map(([to, label]) => (<NavLink key={to} to={to} className="navLink">{label}</NavLink>))}
          <span className="navCtas">
            {me ? <Link className="btn dark" to="/app">Open app</Link> : (<><Link className="btn ghost" to="/login">Log in</Link><Link className="btn dark" to="/signup">Get started</Link></>)}
          </span>
        </nav>
        <button className="navToggle" onClick={() => setOpen(!open)} aria-label="Menu" aria-expanded={open}>{open ? <IconClose /> : <IconMenu />}</button>
      </header>
      <main><Outlet /></main>
      <footer className="foot">
        <div className="footGrid">
          <div>
            <Link to="/" className="brand"><Logo /><span>{BRAND.name}</span></Link>
            <p className="muted small footBlurb">Private on-camera practice for interviews and talks. Expression-based feedback, not a judgement of you.</p>
          </div>
          <div><h4>Product</h4><Link to="/#how">How it works</Link><Link to="/#pricing">Pricing</Link><Link to="/signup">Start free</Link></div>
          <div><h4>Company</h4><Link to="/about">About</Link><Link to="/help">Help centre</Link><Link to="/contact">Contact</Link><Link to="/status">Status</Link></div>
          <div><h4>Legal</h4><Link to="/privacy">Privacy Policy</Link><Link to="/terms">Terms &amp; Conditions</Link></div>
        </div>
        <div className="footBase muted small">
          <span>© {new Date().getFullYear()} <Rich>{BRAND.company}</Rich>. All rights reserved.</span>
          <span>Not a medical, hiring or professional-assessment tool.</span>
        </div>
      </footer>
    </div>
  );
}
