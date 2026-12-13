// Pure helpers for pace and filler words. Transcribed text is counted and discarded; only the totals are ever sent.
export const TRACKED_FILLERS = ["um", "uh", "you know", "basically", "actually", "literally", "sort of", "kind of", "i mean"];

export const countWords = (text) => (text.trim().match(/[\p{L}\p{N}'’-]+/gu) || []).length;

export function countFillers(text) {
  const t = ` ${text.toLowerCase().replace(/[^\p{L}\p{N}'’\s-]/gu, " ").replace(/\s+/g, " ")} `;
  const out = {};
  for (const f of TRACKED_FILLERS) {
    const n = t.split(` ${f} `).length - 1;
    if (n > 0) out[f] = n;
  }
  return out;
}

export function addCounts(a, b) {
  const out = { ...a };
  for (const [k, v] of Object.entries(b)) out[k] = (out[k] || 0) + v;
  return out;
}

/** Browser speech recognition (Chrome, Edge, Safari). Returns null when unsupported. */
export function createSpeechTracker() {
  const SR = typeof window !== "undefined" && (window.SpeechRecognition || window.webkitSpeechRecognition);
  if (!SR) return null;
  let rec = null, active = false, words = 0, fillers = {}, startedAt = 0, endedAt = 0;
  const boot = () => {
    rec = new SR();
    rec.continuous = true; rec.interimResults = false; rec.lang = navigator.language || "en-US";
    rec.onresult = (e) => {
      for (let i = e.resultIndex; i < e.results.length; i++) {
        if (!e.results[i].isFinal) continue;
        const text = e.results[i][0].transcript;
        words += countWords(text); fillers = addCounts(fillers, countFillers(text)); // text is dropped here
      }
    };
    rec.onend = () => { if (active) { try { rec.start(); } catch { /* already restarting */ } } }; // browsers stop after silence
    rec.onerror = () => {};
  };
  return {
    start() { words = 0; fillers = {}; active = true; startedAt = performance.now(); boot(); try { rec.start(); } catch { /* mic busy */ } },
    stop() {
      active = false; endedAt = performance.now();
      try { rec?.stop(); } catch { /* not running */ }
      return { words, speech_seconds: Math.max(0, (endedAt - startedAt) / 1000), fillers };
    },
  };
}
