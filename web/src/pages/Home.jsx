import { Link } from 'react-router-dom';
import { configured, supabase, unwrap } from '../supabase.js';
import { useAsync } from '../hooks.js';
import { countryName, fmtDateTime, riskLabel, sectorLabel } from '../labels.js';
import AlertRow from '../components/AlertRow.jsx';
import Bars from '../components/Bars.jsx';
import Skeleton from '../components/Skeleton.jsx';

const COLS = 'id,title_original,title_fr,product_name,brand,publication_date,sector,risk_level,source_name,country_published,image_url';

export default function Home() {
  const stats = useAsync(async () => (configured ? unwrap(await supabase.rpc('get_public_stats')).data : null), [], { key: 'home:stats' });
  const latest = useAsync(async () => (configured
    ? unwrap(await supabase.from('public_alerts').select(COLS).order('publication_date', { ascending: false }).order('collection_date', { ascending: false }).limit(12)).data
    : []), [], { key: 'home:latest' });
  const s = stats.data;
  return (
    <>
      <h1>Rappels et alertes de produits dans le monde</h1>
      <p className="lede">GPA rassemble les avis publiés par les autorités de surveillance des marchés, les traduit en français et renvoie toujours vers l’avis officiel. La collecte se fait automatiquement toutes les 6 heures.</p>
      <div className="cols">
        <section>
          <div className="section-head"><h2>Dernières alertes</h2><Link to="/alertes">Toutes les alertes</Link></div>
          {latest.error && <div className="error">Impossible de charger les alertes : {latest.error}</div>}
          {latest.loading ? <Skeleton rows={6} /> : latest.data?.length ? (
            <ul className="rows">{latest.data.map((a) => <AlertRow key={a.id} a={a} />)}</ul>
          ) : <p className="muted">Aucune alerte enregistrée pour le moment.</p>}
        </section>
        <aside className="aside">
          <div className="block">
            <div className="figures">
              <div><strong>{s ? s.total : '…'}</strong>alertes enregistrées</div>
              <div><strong>{s ? s.recent : '…'}</strong>sur les 30 derniers jours</div>
            </div>
            <p className="small muted" style={{ margin: 0 }}>Dernière collecte réussie : {s ? fmtDateTime(s.last_collection) : '…'}</p>
          </div>
          {s && (
            <>
              <div className="block"><h3>Par niveau de risque</h3>
                <Bars items={s.by_risk} label={riskLabel} cls={(k) => k} /></div>
              <div className="block"><h3>Par secteur</h3>
                <Bars items={s.by_sector.slice(0, 8)} label={sectorLabel} /></div>
              <div className="block"><h3>Par pays de publication</h3>
                <Bars items={s.by_country.slice(0, 8)} label={countryName} />
                <p className="small muted" style={{ margin: '.5rem 0 0' }}>Couverture partielle : voir les <Link to="/sources">sources</Link> actuellement collectées.</p></div>
            </>
          )}
        </aside>
      </div>
    </>
  );
}
