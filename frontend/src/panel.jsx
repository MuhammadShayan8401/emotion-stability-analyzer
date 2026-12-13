import { Bust, Measure, MoodScale, RulerTile } from "./ui.jsx";

/** The charcoal right-hand panel: ruler tiles, mood scale, and the figure with measurement cards. */
export default function MoodPanel({ title, control, tiles, valence, mean, trends = {}, sub, tag, active = true, children }) {
  return (
    <aside className="dark">
      <div className="darkHead"><h2>{title}</h2>{control}</div>
      <div className="darkGrid">
        <div className="tileCol">
          <RulerTile {...tiles[0]} tone="peach" />
          <RulerTile {...tiles[1]} tone="cyan" />
        </div>
        <MoodScale valence={valence} />
      </div>
      <hr />
      <h3>Expression Mix</h3>
      <div className="darkSub">{sub}</div>
      {tag && <span className="chipGrey">{tag}</span>}
      <div className="figure">
        <div className="mcol">
          <Measure label="Warm (%)" value={mean?.Happy} trend={trends.Happy} />
          <Measure label="Composed (%)" value={mean?.Neutral} trend={trends.Neutral} />
          <Measure label="Tense (%)" value={mean?.Sad} trend={trends.Sad} />
        </div>
        <Bust active={active} />
      </div>
      {children}
    </aside>
  );
}
