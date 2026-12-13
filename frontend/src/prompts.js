export const PROMPTS = [
  { group: "Interview", items: [
    "Tell me about yourself",
    "Why do you want this role?",
    "What is your biggest strength?",
    "Describe a time you handled a conflict",
    "Tell me about a failure and what you learned",
    "Where do you see yourself in five years?",
    "Why should we hire you?",
    "Do you have any questions for us?",
  ] },
  { group: "Public speaking", items: [
    "Introduce yourself in 60 seconds",
    "Explain a complex idea in simple words",
    "Give a one-minute pitch",
    "Open a presentation with a strong hook",
  ] },
];
export const ALL_PROMPTS = PROMPTS.flatMap((g) => g.items);
export const DURATIONS = [[60, "1 min"], [90, "90 s"], [120, "2 min"], [180, "3 min"], [0, "No limit"]];
export const promptOfDay = (d = new Date()) => {
  const day = Math.floor((d - new Date(d.getFullYear(), 0, 0)) / 864e5);
  return ALL_PROMPTS[day % ALL_PROMPTS.length];
};
