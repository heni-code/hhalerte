import { supabase, unwrap } from '../supabase.js';
import { useAsync } from '../hooks.js';
import { countryName, fmtDateTime, riskLabel, sectorLabel } from '../labels.js';
import Bars from '../components/Bars.jsx';
import { SITE } from '../config.js';

const count = async (q) => unwrap(await q).count || 0;

export default function Dashboard() {
  const r = useAsync(async () => {
    const week = new Date(Date.now() - 7 * 864e5).toISOString();
    const [total, pending, unpub, errors, stats, last] = await Promise.all([
      count(supabase.from('alerts').select('id', { count: 'exact', head: true })),
      count(supabase.from('alerts').select('id', { count: 'exact', head: true }).eq('translation_status', 'pending')),
      count(supabase.from('alert_overrides').select('alert_id', { count: 'exact', head: true }).eq('publication_status', 'unpublished')),
      count(supabase.from('collection_logs').select('id', { count: 'exact', head: true }).eq('status', 'error').gte('start_time', week)),
      supabase.rpc('get_public_stats').then((x) => unwrap(x).data),
      unwrap(await supabase.from('collection_logs').select('*').order('start_time', { ascending: false }).limit(5)).data,
    ]);
    return { total, pending, unpub, errors, stats, last };
  }, []);
  if (r.loading) return <p>Chargement…</p>;
  if (r.error) return <div className="error">{r.error}</div>;
  const { total, pending, unpub, errors, stats, last } = r.data;
  const published = stats.total;
  return (
    <>
      <div className="aside"><div className="block"><div className="figures">
        <div><strong>{total}</strong>alertes en base</div>
        <div><strong>{published}</strong>publiées</div>
        <div><strong>{unpub}</strong>dépubliées à la main</div>
        <div><strong>{pending}</strong>traductions en attente</div>
        <div><strong style={{ color: errors ? 'var(--high)' : undefined }}>{errors}</strong>collectes en erreur (7 j)</div>
      </div></div></div>
      <div className="callout">Pour lancer une collecte maintenant : <a href={SITE.actionsUrl} target="_blank" rel="noopener noreferrer">ouvrir « Collecte GPA » sur GitHub</a>, puis « Run workflow ». Les traductions en attente sont rattrapées automatiquement à chaque collecte.</div>
      <div className="cols" style={{ gridTemplateColumns: 'repeat(auto-fit,minmax(18rem,1fr))' }}>
        <div className="aside"><div className="block"><h3>Par risque</h3><Bars items={stats.by_risk} label={riskLabel} cls={(k) => k} /></div></div>
        <div className="aside"><div className="block"><h3>Par secteur</h3><Bars items={stats.by_sector} label={sectorLabel} /></div></div>
        <div className="aside"><div className="block"><h3>Par pays</h3><Bars items={stats.by_country} label={countryName} /></div></div>
      </div>
      <h2>Dernières collectes</h2>
      <LogsTable rows={last} />
    </>
  );
}

export function LogsTable({ rows }) {
  return (
    <div className="tablewrap"><table>
      <thead><tr><th>Début</th><th>Source</th><th>Statut</th><th>Trouvées</th><th>Ajoutées</th><th>Mises à jour</th><th>Ignorées</th><th>Erreur</th></tr></thead>
      <tbody>{rows.map((l) => (
        <tr key={l.id}><td>{fmtDateTime(l.start_time)}</td><td>{l.source_id}</td>
          <td className={l.status === 'success' ? 'status-ok' : l.status === 'error' ? 'status-err' : ''}>{l.status === 'success' ? 'Réussie' : l.status === 'error' ? 'Erreur' : 'En cours'}</td>
          <td>{l.records_found}</td><td>{l.records_inserted}</td><td>{l.records_updated}</td><td>{l.records_ignored}</td>
          <td className="small">{l.error_message || ''}</td></tr>))}
        {!rows.length && <tr><td colSpan="8">Aucune collecte enregistrée.</td></tr>}
      </tbody>
    </table></div>
  );
}
