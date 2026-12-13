export default function Header({ title, sub, right }) {
  return (
    <header className="head">
      <div><h1>{title}</h1><div className="sub">{sub}</div></div>
      <span className="grow" />{right}
    </header>
  );
}
