export default function Skeleton({ rows = 6 }) {
  return (
    <ul className="rows" aria-hidden="true" style={{ borderTop: '2px solid var(--ink)' }}>
      {Array.from({ length: rows }, (_, i) => (
        <li className="row skel" key={i}>
          <span className="bar" />
          <div className="date"><div className="line" style={{ width: '70%' }} /></div>
          <div className="body">
            <div className="line" style={{ width: `${60 + ((i * 13) % 30)}%`, height: '1.1rem' }} />
            <div className="line" style={{ width: '35%' }} />
            <div className="line" style={{ width: '55%' }} />
          </div>
        </li>
      ))}
    </ul>
  );
}
