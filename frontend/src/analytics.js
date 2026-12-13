// Optional, privacy-friendly analytics (Plausible). Does nothing unless VITE_PLAUSIBLE_DOMAIN is set. No personal data is sent.
const DOMAIN = import.meta.env.VITE_PLAUSIBLE_DOMAIN;

export function initAnalytics() {
  if (!DOMAIN || document.querySelector("script[data-analytics]")) return;
  const s = document.createElement("script");
  s.defer = true; s.dataset.domain = DOMAIN; s.dataset.analytics = "1";
  s.src = "https://plausible.io/js/script.js";
  document.head.appendChild(s);
  window.plausible = window.plausible || function () { (window.plausible.q = window.plausible.q || []).push(arguments); };
}
/** track("Signup") / track("Session finished", { prompt: "custom" }) */
export function track(name, props) {
  try { window.plausible?.(name, props ? { props } : undefined); } catch { /* blocked by an ad blocker: ignore */ }
}
