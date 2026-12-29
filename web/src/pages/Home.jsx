import { Link } from 'react-router-dom';
import { configured, supabase, unwrap } from '../supabase.js';
import { useAsync } from '../hooks.js';
import { countryName, fmtDate, fmtDateTime, measureLabel, riskLabel, sectorLabel } from '../labels.js';
import AlertRow from '../components/AlertRow.jsx';
import Bars from '../components/Bars.jsx';
import MonthChart from '../components/MonthChart.jsx';
import Skeleton from '../components/Skeleton.jsx';

const COLS = 'id,title_original,title_fr,product_name,brand,publication_date,sector,risk_level,country_published,image_url';
const nf = (n) => Number(n).toLocaleString('fr-FR');
const has = (v) => v !== undefined && v !== null;

function Fig({ value, label, note, tone = '' }) {
  return (
    <div className={`kpi ${tone}`}>
      <strong>{value}</strong>
      <span>{label}</span>
      {note && <small>{note}</small>}
    </div>
  );
}

// Part de risque élevé par secteur (secteurs d'au moins 20 alertes)
function ShareBars({ items }) {
  return (
    <ul className="bars">
      {items.map((i) => {
        const pct = Math.round((i.high / i.n) * 100);
        return (
          <li key={i.key ?? 'none'} title={`${i.high} alertes à risque élevé sur ${i.n}`}>
            <span className="lbl">{sectorLabel(i.key)}</span>
            <span className="track"><span className="fill high" style={{ width: `${pct}%`, display: 'block' }} /></span>
            <span className="n">{pct} %</span>
          </li>
        );
      })}
    </ul>
  );
}

export default function Home() {
  const stats = useAsync(async () => (configured ? unwrap(await supabase.rpc('get_public_stats')).data : null), [], { key: 'home:stats' });
  const latest = useAsync(async () => (configured
    ? unwrap(await supabase.from('public_alerts').select(COLS).order('publication_date', { ascending: false }).order('collection_date', { ascending: false }).limit(10)).data
    : []), [], { key: 'home:latest' });
  const s = stats.data;
  const richer = s && has(s.last7);      // nouvelles statistiques disponibles (migration 006 exécutée)
  const pctHigh = s && s.recent > 0 ? Math.round((s.high30 / s.recent) * 100) : null;

  return (
    <>
      <h1>Rappels et alertes de produits dans le monde</h1>
      <p className="lede">GPA rassemble les avis publiés par les autorités de surveillance des marchés, les traduit en français et renvoie toujours vers l’avis officiel. La collecte se fait automatiquement toutes les 6 heures.</p>

      <section className="kpis" aria-label="Chiffres clés">
        <Fig value={s ? nf(s.total) : '…'} label="alertes enregistrées" note={richer && s.first_date ? `depuis le ${fmtDate(s.first_date)}` : null} />
        {richer && <Fig value={nf(s.last7)} label="sur les 7 derniers jours" />}
        <Fig value={s ? nf(s.recent) : '…'} label="sur les 30 derniers jours" />
        {richer && pctHigh !== null && <Fig value={`${pctHigh} %`} label="à risque élevé (30 jours)" tone="high" note={`${nf(s.high30)} alertes`} />}
        {richer && <Fig value={nf(s.sources)} label="organismes sources" note={`${nf(s.countries)} pays de publication`} />}
      </section>
      <p className="small muted kpi-note">Dernière collecte réussie : {s ? fmtDateTime(s.last_collection) : '…'}. Le niveau de risque est une classification indicative de GPA, pas une évaluation officielle.</p>

      <div className="cols">
        <section>
          <div className="section-head"><h2>Dernières alertes</h2><Link to="/alertes">Toutes les alertes</Link></div>
          {latest.error && <div className="error">Impossible de charger les alertes : {latest.error}</div>}
          {latest.loading ? <Skeleton rows={6} /> : latest.data?.length ? (
            <ul className="rows">{latest.data.map((a) => <AlertRow key={a.id} a={a} compact />)}</ul>
          ) : <p className="muted">Aucune alerte enregistrée pour le moment.</p>}
          <p style={{ marginTop: '1rem' }}><Link className="btn" to="/alertes">Rechercher dans toutes les alertes</Link></p>
        </section>
        <aside className="aside">
          {s && (
            <>
              <div className="block"><h3>Par niveau de risque</h3>
                <Bars items={s.by_risk} label={riskLabel} cls={(k) => k} /></div>
              <div className="block"><h3>Par secteur</h3>
                <Bars items={s.by_sector.slice(0, 8)} label={sectorLabel} /></div>
            </>
          )}
        </aside>
      </div>

      {richer && (
        <section className="stats" aria-label="Statistiques détaillées">
          <div className="section-head"><h2>Statistiques</h2><Link to="/sources">Sources collectées</Link></div>
          <div className="stat-grid">
            <div className="block span2"><h3>Alertes publiées par mois</h3><MonthChart items={s.by_month} /></div>
            <div className="block"><h3>Par organisme source</h3><Bars items={s.by_source.slice(0, 8)} /></div>
            <div className="block"><h3>Par pays de publication</h3>
              <Bars items={s.by_country.slice(0, 8)} label={countryName} /></div>
            {s.sector_risk?.length > 0 && (
              <div className="block"><h3>Part de risque élevé par secteur</h3><ShareBars items={s.sector_risk.slice(0, 8)} />
                <p className="small muted" style={{ margin: '.5rem 0 0' }}>Secteurs d’au moins 20 alertes.</p></div>
            )}
            {s.by_measure?.length > 0 && (
              <div className="block"><h3>Type de mesure</h3><Bars items={s.by_measure} label={measureLabel} /></div>
            )}
            {s.top_brands?.length > 0 && (
              <div className="block"><h3>Marques les plus citées</h3><Bars items={s.top_brands} /></div>
            )}
          </div>
          <p className="small muted">Couverture partielle : ces chiffres portent sur les sources actuellement collectées et ne représentent pas l’ensemble des rappels dans le monde.</p>
        </section>
      )}
    </>
  );
}
