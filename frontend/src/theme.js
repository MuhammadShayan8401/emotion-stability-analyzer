// Palette taken from the reference: warm amber, teal and rose on cream, with a charcoal side panel
export const TONE = {
  Happy: { c: "#d98a2b", tint: "#fde9cc" },
  Neutral: { c: "#3f8f98", tint: "#d3f2f5" },
  Sad: { c: "#c96a6a", tint: "#fbe1e4" },
};
export const MOOD = { Happy: TONE.Happy.c, Neutral: TONE.Neutral.c, Sad: TONE.Sad.c };
export const MOODS = ["Happy", "Neutral", "Sad"]; // model groups (API keys)
// What the coaching UI calls them. Honest wording: these are expression groups, not feelings or confidence.
export const LABEL = { Happy: "Warm", Neutral: "Composed", Sad: "Tense" };
export const HINT = { Happy: "smile-like expression", Neutral: "relaxed, neutral expression", Sad: "strained, low or tight expression" };
