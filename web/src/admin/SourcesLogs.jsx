import { useState } from 'react';
import { supabase, unwrap } from '../supabase.js';
import { useAsync } from '../hooks.js';
import { countryName, fmtDateTime } from '../labels.js';
import { LogsTable } from './Dashboard.jsx';

export default function SourcesLogs() {
  const [n, setN] = useState(0);
  const [msg, setMsg] = useState('');
  const r = useAsync(async () => ({
    sources: unwrap(await supabase.from('sources').select('*').order('id')).data,
    logs: unwrap(await supabase.from('collection_logs').select('*').order('start_time', { ascending: false }).limit(60)).data,
  }), [n]);
  const toggle = async (s) => {
    setMsg('');
    const { error } = await supabase.from('sources').update({ active: !s.active }).eq('id', s.id);
    setMsg(error ? `Erreur : ${error.message}` : s.active ? `Source « ${s.id} » désactivée.` : `Source « ${s.id} » activée. Un connecteur doit exister pour qu’elle soit collectée.`);
    setN(n + 1);
  };
  if (r.loading) return <p>Chargement…</p>;
  if (r.error) return <div className="error">{r.error}</div>;
  return (
    <>
      <h2>Sources</h2>
      <p className="small muted">Désactiver une source la retire de la collecte planifiée. Seules les sources dotées d’un connecteur (aujourd’hui : CPSC) peuvent être collectées.</p>
      {msg && <div className="callout">{msg}</div>}
      <div className="tablewrap"><table>
        <thead><tr><th>Identifiant</th><th>Nom</th><th>Pays</th><th>Type</th><th>Dernière collecte réussie</th><th>Active</th><th></th></tr></thead>
        <tbody>{r.data.sources.map((s) => (
          <tr key={s.id}><td>{s.id}</td><td>{s.name}</td><td>{countryName(s.country)}</td><td>{s.source_type}</td>
            <td>{fmtDateTime(s.last_successful_collection)}</td><td>{s.active ? 'Oui' : 'Non'}</td>
            <td><button className="btn ghost small" onClick={() => toggle(s)}>{s.active ? 'Désactiver' : 'Activer'}</button></td></tr>))}</tbody>
      </table></div>
      <h2 style={{ marginTop: '1.5rem' }}>Historique des collectes</h2>
      <LogsTable rows={r.data.logs} />
    </>
  );
}
