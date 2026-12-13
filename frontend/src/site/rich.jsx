// Renders text where [[like this]] is a highlighted placeholder the owner must fill in before launch.
export function Rich({ children }) {
  return String(children).split(/(\[\[.*?\]\])/g).map((part, i) =>
    part.startsWith("[[") ? <mark key={i} className="ph">{part.slice(2, -2)}</mark> : <span key={i}>{part}</span>
  );
}
