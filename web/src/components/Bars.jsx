export default function Bars({ items, label = (k) => k, cls = () => '' }) {
  const max = Math.max(1, ...items.map((i) => i.n));
  return (
    <ul className="bars">
      {items.map((i) => (
        <li key={i.key ?? 'none'}>
          <span className="lbl" title={label(i.key)}>{label(i.key)}</span>
          <span className="track"><span className={`fill ${cls(i.key)}`} style={{ width: `${(i.n / max) * 100}%`, display: 'block' }} /></span>
          <span className="n">{i.n}</span>
        </li>
      ))}
    </ul>
  );
}
