import { useState } from 'react';
import { Link } from 'react-router-dom';
import { configured, supabase, unwrap } from '../supabase.js';
import { useAsync } from '../hooks.js';
import { countryName, fmtDate, fmtDateTime, measureLabel, riskLabel, sectorLabel } from '../labels.js';
import AlertRow from '../components/AlertRow.jsx';

const COLS = 'id,title_original,title_fr,product_name,brand,publication_date,sector,risk_level,country_published,country_origin,source_name,image_url,hazard_original,hazard_fr';
const nf = (n) => Number(n ?? 0).toLocaleString('fr-FR');
const pct = (n, total) => (total ? Math.round((n / total) * 100) : 0);
const COLORS = { high: '#b3261e', medium: '#a85b00', low: '#2e6b4a' };

const CSS = `
.h-intro{font-size:1.12rem;max-width:none}
.h-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(11rem,1fr));gap:.75rem;margin:1.25rem 0 .5rem}
.h-card{background:var(--surface,#fff);border:1px solid var(--rule,#d9e2ec);border-radius:8px;padding:1.1rem 1.25rem;min-width:0}
.h-kpi{border-top:4px solid var(--ink,#102a43)}.h-kpi.high{border-top-color:#b3261e}
.h-kpi strong{display:block;font-size:2.1rem;line-height:1.15;font-variant-numeric:tabular-nums}
.h-kpi span{display:block;font-weight:600}.h-kpi small{color:var(--muted,#52606d)}
.h-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,21rem),1fr));gap:1rem;margin:.75rem 0 2rem}
.h-wide{grid-column:1/-1}
.h-card h3{margin:0 0 .75rem;font-size:1.1rem}
.h-list{list-style:none;margin:0;padding:0;display:grid;gap:.7rem}
.h-line{display:flex;justify-content:space-between;gap:1rem;font-size:.95rem}
.h-line b{white-space:nowrap;font-variant-numeric:tabular-nums}
.h-track{display:flex;height:.55rem;background:#e6ebf1;border-radius:99px;overflow:hidden;margin-top:.2rem}
.h-track i{display:block;height:100%}
.h-months{display:flex;align-items:flex-end;gap:.4rem;height:13rem;overflow-x:auto}
.h-month{flex:1;min-width:2.6rem;height:100%;display:flex;flex-direction:column;justify-content:flex-end;text-align:center;font-size:.8rem}
.h-col{display:flex;flex-direction:column;justify-content:flex-end;background:#3b5a82;border-radius:4px 4px 0 0;overflow:hidden}
.h-col i{display:block;background:#b3261e}
.h-key{display:inline-block;width:.8rem;height:.8rem;border-radius:2px;margin:0 .35rem 0 1rem;vertical-align:-1px}
.h-card table{width:100%;font-size:.9rem;border-collapse:collapse}.h-card td,.h-card th{padding:.25rem .5rem;text-align:left;border-bottom:1px solid var(--rule,#d9e2ec)}
.h-card summary{cursor:pointer;margin-top:.75rem}
`;

function Kpi({ value, label, note, tone = '' }) {
  return <div className={`h-card h-kpi ${tone}`}><strong>{value}</strong><span>{label}</span>{note && <small>{note}</small>}</div>;
}

// Classement : libellé complet, valeur écrite, barre décorative.
function Rank({ title, items, label = (k) => k, color = '#3b5a82', share }) {
  if (!items?.length) return null;
  const max = share ? 100 : Math.max(...items.map((i) => i.n));
  return (
    <section className="h-card">
      <h3>{title}</h3>
      <ul className="h-list">
        {items.map((i) => {
          const v = share ? pct(i.high, i.n) : i.n;
          return (
            <li key={i.key ?? 'none'}>
              <div className="h-line"><span>{label(i.key) || 'Non précisé'}</span><b>{share ? `${v} % (${nf(i.high)} sur ${nf(i.n)})` : nf(v)}</b></div>
              <div className="h-track" aria-hidden="true"><i style={{ width: `${pct(v, max)}%`, background: color }} /></div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function Risk({ items }) {
  const total = items.reduce((t, i) => t + i.n, 0);
  const sorted = ['high', 'medium', 'low'].map((k) => items.find((i) => i.key === k)).filter(Boolean);
  return (
    <section className="h-card h-wide">
      <h3>Répartition par niveau de risque</h3>
      <div className="h-track" style={{ height: '1.1rem' }} aria-hidden="true">
        {sorted.map((i) => <i key={i.key} style={{ width: `${(i.n / total) * 100}%`, background: COLORS[i.key] }} />)}
      </div>
      <p style={{ margin: '.6rem 0 0', maxWidth: 'none' }}>
        {sorted.map((i) => (
          <span key={i.key}><span className="h-key" style={{ background: COLORS[i.key] }} aria-hidden="true" />{riskLabel(i.key)} : <b>{nf(i.n)}</b> ({pct(i.n, total)} %)</span>
        ))}
      </p>
    </section>
  );
}

function Months({ items }) {
  if (!items?.length) return null;
  const max = Math.max(...items.map((i) => i.n));
  const month = (k, style) => new Date(`${k}-01T12:00:00`).toLocaleDateString('fr-FR', { month: style, year: '2-digit' });
  return (
    <section className="h-card h-wide">
      <h3>Alertes publiées par mois</h3>
      <p className="small muted"><span className="h-key" style={{ background: '#b3261e', marginLeft: 0 }} />Risque élevé<span className="h-key" style={{ background: '#3b5a82' }} />Autres niveaux</p>
      <div className="h-months" aria-hidden="true">
        {items.map((i) => (
          <div className="h-month" key={i.key}>
            <b>{nf(i.n)}</b>
            <div className="h-col" style={{ height: `${(i.n / max) * 75}%` }}><i style={{ height: `${pct(i.high, i.n)}%` }} /></div>
            <span>{month(i.key, 'short')}</span>
          </div>
        ))}
      </div>
      <details>
        <summary>Voir les chiffres en tableau</summary>
        <table>
          <thead><tr><th scope="col">Mois</th><th scope="col">Alertes</th><th scope="col">Dont risque élevé</th></tr></thead>
          <tbody>{items.map((i) => <tr key={i.key}><th scope="row">{month(i.key, 'long')}</th><td>{nf(i.n)}</td><td>{nf(i.high)}</td></tr>)}</tbody>
        </table>
      </details>
    </section>
  );
}

export default function Home() {
  const [all, setAll] = useState(false);
  const stats = useAsync(async () => (configured ? unwrap(await supabase.rpc('get_public_stats')).data : null), [], { key: 'home:stats' });
  const latest = useAsync(async () => {
    if (!configured) return [];
    const depuis = new Date(Date.now() - 48 * 3600 * 1000).toISOString().slice(0, 10);
    return unwrap(await supabase.from('public_alerts').select(COLS).gte('publication_date', depuis)
      .order('publication_date', { ascending: false }).order('collection_date', { ascending: false }).limit(200)).data;
  }, [], { key: 'home:48h' });
  const s = stats.data;
  const richer = s && s.last7 != null;
  const list = latest.data || [];

  return (
    <>
      <style>{CSS}</style>
      <h1>Rappels et alertes de produits dans le monde</h1>
      <p className="h-intro">GPA rassemble les avis publiés par les autorités de surveillance des marchés, les traduit en français et renvoie toujours vers l’avis officiel. La collecte se fait automatiquement toutes les 6 heures.</p>
      <Link className="btn" to="/alertes">Rechercher une alerte</Link>

      {stats.error && <div className="error">Impossible de charger les statistiques : {stats.error}</div>}
      <section className="h-kpis" aria-label="Chiffres clés">
        <Kpi value={s ? nf(s.total) : '…'} label="alertes enregistrées" note={s?.first_date && `depuis le ${fmtDate(s.first_date)}`} />
        {richer && <Kpi value={nf(s.last7)} label="sur les 7 derniers jours" />}
        <Kpi value={s ? nf(s.recent) : '…'} label="sur les 30 derniers jours" />
        {richer && <Kpi tone="high" value={`${pct(s.high30, s.recent)} %`} label="à risque élevé (30 jours)" note={`${nf(s.high30)} alertes`} />}
        {richer && <Kpi value={nf(s.sources)} label="organismes sources" note={`${nf(s.countries)} pays de publication`} />}
      </section>
      <p className="small muted" style={{ maxWidth: 'none' }}>Dernière collecte réussie : {s ? fmtDateTime(s.last_collection) : '…'}. Le niveau de risque est une classification indicative de GPA, pas une évaluation officielle.</p>

      <section aria-labelledby="h-48">
        <div className="section-head"><h2 id="h-48">Alertes des dernières 48 heures</h2><Link to="/alertes">Toutes les alertes</Link></div>
        {latest.error && <div className="error">Impossible de charger les alertes : {latest.error}</div>}
        {latest.loading ? <p className="muted">Chargement…</p> : list.length ? (
          <ul className="rows">{(all ? list : list.slice(0, 8)).map((a) => <AlertRow key={a.id} a={a} compact />)}</ul>
        ) : <p className="muted">Aucune alerte publiée au cours des dernières 48 heures.</p>}
        {list.length > 8 && <p><button type="button" className="btn" onClick={() => setAll(!all)} aria-expanded={all}>{all ? 'Réduire la liste' : `Afficher les ${list.length} alertes`}</button></p>}
      </section>

      {s && (
        <section aria-labelledby="h-stats">
          <div className="section-head"><h2 id="h-stats">Statistiques</h2><Link to="/sources">Sources collectées</Link></div>
          <div className="h-grid">
            <Risk items={s.by_risk} />
            <Months items={s.by_month} />
            <Rank title="Par secteur" items={s.by_sector.slice(0, 8)} label={sectorLabel} />
            <Rank title="Par organisme source" items={s.by_source?.slice(0, 8)} />
            <Rank title="Par pays de publication" items={s.by_country.slice(0, 8)} label={countryName} />
            <Rank title="Part de risque élevé par secteur (au moins 20 alertes)" items={s.sector_risk?.slice(0, 8)} label={sectorLabel} color="#b3261e" share />
            <Rank title="Type de mesure" items={s.by_measure} label={measureLabel} />
            <Rank title="Marques les plus citées" items={s.top_brands} />
          </div>
          <p className="small muted" style={{ maxWidth: 'none' }}>Couverture partielle : ces chiffres portent sur les sources actuellement collectées et ne représentent pas l’ensemble des rappels dans le monde.</p>
        </section>
      )}
    </>
  );
}
