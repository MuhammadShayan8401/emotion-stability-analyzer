const P = { width: 22, height: 22, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 1.7, strokeLinecap: "round", strokeLinejoin: "round" };
export const IconGrid = () => (<svg {...P}><rect x="4" y="4" width="7" height="7" rx="1.5" fill="currentColor" stroke="none" /><rect x="13" y="4" width="7" height="5" rx="1.5" fill="currentColor" stroke="none" /><rect x="4" y="13" width="7" height="7" rx="1.5" fill="currentColor" stroke="none" opacity=".0" /><rect x="13" y="11" width="7" height="9" rx="1.5" fill="currentColor" stroke="none" /><rect x="4" y="13" width="7" height="7" rx="1.5" fill="currentColor" stroke="none" /></svg>);
export const IconCamera = () => (<svg {...P}><path d="M3 8a2 2 0 0 1 2-2h2l1.5-2h7L17 6h2a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" /><circle cx="12" cy="13" r="3.5" /></svg>);
export const IconChat = () => (<svg {...P}><rect x="3.5" y="5" width="17" height="12.5" rx="4" /><path d="M9 21l3-3.5M9.5 11h.01M14.5 11h.01" /></svg>);
export const IconCalendar = () => (<svg {...P}><rect x="3.5" y="5" width="17" height="15" rx="2.5" /><path d="M3.5 10h17M8 3v4M16 3v4" /><rect x="7" y="13" width="3.5" height="3" rx=".8" fill="currentColor" stroke="none" /></svg>);
export const IconPie = () => (<svg {...P}><path d="M12 4a8 8 0 1 0 8 8h-8z" /><path d="M15 3.4A8 8 0 0 1 20.6 9H15z" /></svg>);
export const IconShield = () => (<svg {...P}><circle cx="12" cy="12" r="3" /><path d="M12 3v2.5M12 18.5V21M3 12h2.5M18.5 12H21M5.6 5.6l1.8 1.8M16.6 16.6l1.8 1.8M18.4 5.6l-1.8 1.8M7.4 16.6l-1.8 1.8" /></svg>);
export const IconLogout = () => (<svg {...P}><path d="M9 4H5.5A1.5 1.5 0 0 0 4 5.5v13A1.5 1.5 0 0 0 5.5 20H9M15 8l4 4-4 4M19 12H9" /></svg>);
export const IconSend = () => (<svg {...P} width="18" height="18"><path d="M12 19V5M5 12l7-7 7 7" /></svg>);
export const IconClose = () => (<svg {...P} width="16" height="16"><path d="M6 6l12 12M18 6L6 18" /></svg>);
export const IconChevron = () => (<svg {...P} width="14" height="14"><path d="M6 9l6 6 6-6" /></svg>);
export const IconArrow = ({ up }) => (<svg {...P} width="16" height="16" style={{ transform: up ? "none" : "rotate(180deg)" }}><path d="M12 19V5M6 11l6-6 6 6" /></svg>);
export const Logo = () => (
  <svg width="38" height="38" viewBox="0 0 40 40" fill="none" stroke="#e29a3a" strokeWidth="3">
    <path d="M20 4c6 0 11 5 11 11 0 4-3 7-7 9 4 1 8 4 8 9" strokeLinecap="round" opacity="0" />
    <rect x="6" y="6" width="19" height="19" rx="9.5" transform="rotate(45 15.5 15.5)" />
    <rect x="15" y="15" width="19" height="19" rx="9.5" transform="rotate(45 24.5 24.5)" />
  </svg>
);
export const IconPlay = () => (<svg {...P} width="18" height="18"><path d="M7 5l12 7-12 7z" fill="currentColor" /></svg>);
export const IconCheck = () => (<svg {...P} width="18" height="18"><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>);
export const IconLock = () => (<svg {...P}><rect x="5" y="11" width="14" height="9" rx="2.5" /><path d="M8 11V8a4 4 0 0 1 8 0v3" /></svg>);
export const IconChart = () => (<svg {...P}><path d="M4 19V5M4 19h16M8 15l3-4 3 2 4-6" /></svg>);
export const IconTimer = () => (<svg {...P}><circle cx="12" cy="13.5" r="7" /><path d="M12 10v4l2.5 1.5M9.5 3h5" /></svg>);
export const IconEye = () => (<svg {...P}><path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z" /><circle cx="12" cy="12" r="2.8" /></svg>);
export const IconUsers = () => (<svg {...P}><circle cx="9" cy="8.5" r="3.2" /><path d="M3 19c.6-3.3 3-5 6-5s5.4 1.7 6 5M16 5.6a3.1 3.1 0 0 1 0 5.8M18 14.4c1.7.6 2.8 2.2 3 4.6" /></svg>);
export const IconMenu = () => (<svg {...P}><path d="M4 7h16M4 12h16M4 17h16" /></svg>);
