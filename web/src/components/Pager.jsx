export default function Pager({ page, total, size, onChange }) {
  const pages = Math.max(1, Math.ceil(total / size));
  const go = (p) => { onChange(p); window.scrollTo({ top: 0, behavior: 'smooth' }); };
  return (
    <div className="pager">
      <button className="btn ghost small" disabled={page <= 1} onClick={() => go(page - 1)}>Page précédente</button>
      <span className="small muted">Page {page} sur {pages} — {total} résultat{total > 1 ? 's' : ''}</span>
      <button className="btn ghost small" disabled={page >= pages} onClick={() => go(page + 1)}>Page suivante</button>
    </div>
  );
}
