import { Link, Route, Routes } from "react-router-dom";
import AppShell from "./pages/AppShell.jsx";
import AuthPage from "./pages/AuthPage.jsx";
import About from "./site/About.jsx";
import Contact from "./site/Contact.jsx";
import Help from "./site/Help.jsx";
import Landing from "./site/Landing.jsx";
import { Privacy, Terms } from "./site/Legal.jsx";
import SiteLayout from "./site/SiteLayout.jsx";
import Status from "./site/Status.jsx";

function NotFound() {
  return (
    <div className="center"><div className="card" style={{ textAlign: "center" }}><h1>Page not found</h1><p className="muted">That page does not exist.</p><Link className="btn dark" to="/">Back to home</Link></div></div>
  );
}

export default function App() {
  return (
    <Routes>
      <Route element={<SiteLayout />}>
        <Route index element={<Landing />} />
        <Route path="about" element={<About />} />
        <Route path="privacy" element={<Privacy />} />
        <Route path="terms" element={<Terms />} />
        <Route path="contact" element={<Contact />} />
        <Route path="help" element={<Help />} />
        <Route path="status" element={<Status />} />
      </Route>
      <Route path="login" element={<AuthPage mode="login" />} />
      <Route path="signup" element={<AuthPage mode="signup" />} />
      <Route path="app/*" element={<AppShell />} />
      <Route path="*" element={<NotFound />} />
    </Routes>
  );
}
