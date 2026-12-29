import { useState } from 'react';
import { Link } from 'react-router-dom';
import { configured, supabase, unwrap } from '../supabase.js';
import { useAsync } from '../hooks.js';
import { fmtDateTime } from '../labels.js';
import AlertRow from '../components/AlertRow.jsx';

const COLS = 'id,title_original,title_fr,product_name,brand,publication_date,sector,risk_level,country_published,country_origin,source_name,image_url,hazard_original,hazard_fr';

const CSS = `
.h-intro{font-size:1.12rem;max-width:none}
.h-actions{display:flex;flex-wrap:wrap;gap:.75rem;margin:1rem 0 .75rem}
`;

export default function Home() {
  const [all, setAll] = useState(false);
  const last = useAsync(async () => {
    if (!configured) return null;
    const r = unwrap(await supabase.from('sources').select('last_successful_collection').not('last_successful_collection', 'is', null)
      .order('last_successful_collection', { ascending: false }).limit(1)).data;
    return r?.[0]?.last_successful_collection || null;
  }, [], { key: 'home:last' });
  const latest = useAsync(async () => {
    if (!configured) return [];
    const depuis = new Date(Date.now() - 48 * 3600 * 1000).toISOString().slice(0, 10);
    return unwrap(await supabase.from('public_alerts').select(COLS).gte('publication_date', depuis)
      .order('publication_date', { ascending: false }).order('collection_date', { ascending: false }).limit(200)).data;
  }, [], { key: 'home:48h' });
  const list = latest.data || [];

  return (
    <>
      <style>{CSS}</style>
      <h1>Rappels et alertes de produits dans le monde</h1>
      <p className="h-intro">GPA rassemble les avis publiés par les autorités de surveillance des marchés, les traduit en français et renvoie toujours vers l’avis officiel. La collecte se fait automatiquement toutes les 6 heures.</p>
      <div className="h-actions">
        <Link className="btn" to="/alertes">Rechercher une alerte</Link>
        <Link className="btn ghost" to="/stats">Voir les statistiques</Link>
      </div>
      <p className="small muted" style={{ maxWidth: 'none' }}>Dernière collecte réussie : {last.data ? fmtDateTime(last.data) : '…'}. Le niveau de risque est une classification indicative de GPA, pas une évaluation officielle.</p>

      <section aria-labelledby="h-48">
        <div className="section-head"><h2 id="h-48">Alertes des dernières 48 heures</h2><Link to="/alertes">Toutes les alertes</Link></div>
        {latest.error && <div className="error">Impossible de charger les alertes : {latest.error}</div>}
        {latest.loading ? <p className="muted">Chargement…</p> : list.length ? (
          <ul className="rows">{(all ? list : list.slice(0, 8)).map((a) => <AlertRow key={a.id} a={a} compact />)}</ul>
        ) : <p className="muted">Aucune alerte publiée au cours des dernières 48 heures.</p>}
        {list.length > 8 && <p><button type="button" className="btn" onClick={() => setAll(!all)} aria-expanded={all}>{all ? 'Réduire la liste' : `Afficher les ${list.length} alertes`}</button></p>}
      </section>
    </>
  );
}
