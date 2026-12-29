// Histogramme mensuel en SVG (sans bibliothèque) : total par mois, dont la part « risque élevé » en rouge.
const mois = (k) => {
  const [y, m] = k.split('-').map(Number);
  return new Date(y, m - 1, 1).toLocaleDateString('fr-FR', { month: 'short' }).replace('.', '');
};
const full = (k) => {
  const [y, m] = k.split('-').map(Number);
  return new Date(y, m - 1, 1).toLocaleDateString('fr-FR', { month: 'long', year: 'numeric' });
};

export default function MonthChart({ items }) {
  if (!items?.length) return <p className="muted small">Pas encore assez de données.</p>;
  const W = 640, H = 200, top = 22, bottom = 26, left = 4;
  const max = Math.max(1, ...items.map((i) => i.n));
  const slot = (W - left) / items.length;
  const bw = Math.min(44, slot * 0.66);
  const ch = H - top - bottom;
  return (
    <figure className="chart">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Nombre d’alertes publiées par mois">
        <line x1="0" x2={W} y1={H - bottom} y2={H - bottom} stroke="var(--rule)" />
        {items.map((i, idx) => {
          const x = left + idx * slot + (slot - bw) / 2;
          const h = (i.n / max) * ch, hh = (i.high / max) * ch;
          return (
            <g key={i.key}>
              <title>{`${full(i.key)} : ${i.n} alertes dont ${i.high} à risque élevé`}</title>
              <rect x={x} y={H - bottom - h} width={bw} height={h} fill="var(--ink)" />
              <rect x={x} y={H - bottom - hh} width={bw} height={hh} fill="var(--high)" />
              <text x={x + bw / 2} y={H - bottom - h - 5} textAnchor="middle" fontSize="12" fill="var(--ink)">{i.n.toLocaleString('fr-FR')}</text>
              <text x={x + bw / 2} y={H - 8} textAnchor="middle" fontSize="12" fill="var(--muted)">{mois(i.key)}</text>
            </g>
          );
        })}
      </svg>
      <figcaption className="small muted"><span className="swatch" style={{ background: 'var(--ink)' }} /> Alertes publiées <span className="swatch" style={{ background: 'var(--high)' }} /> dont risque élevé</figcaption>
    </figure>
  );
}
