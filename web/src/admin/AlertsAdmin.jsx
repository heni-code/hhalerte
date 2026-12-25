import { useState } from 'react';
import { supabase, unwrap } from '../supabase.js';
import { useAsync } from '../hooks.js';
import { SECTORS, RISKS, MEASURES, fmtDate, riskLabel, sectorLabel, titleOf } from '../labels.js';
import Pager from '../components/Pager.jsx';
import { effective, one, exportCsv, exportXlsx } from './exportData.js';

const SIZE = 25;
const clean = (s) => (s || '').replace(/[%,()*\\_]/g, ' ').trim();

function Edit({ a, user, onClose, onSaved }) {
  const e = effective(a);
  const [f, setF] = useState({ title_fr: e.title_fr || '', hazard_fr: e.hazard_fr || '', description_fr: e.description_fr || '',
    sector: e.sector || 'other', risk_level: e.risk_level || 'low', publication_status: e.publication_status });
  const [err, setErr] = useState(''); const [busy, setBusy] = useState(false);
  const set = (k) => (ev) => setF({ ...f, [k]: ev.target.value });
  const save = async () => {
    setBusy(true); setErr('');
    const diff = (v, auto) => ((v ?? '').trim() === (auto ?? '').trim() ? null : v.trim());
    const payload = {
      alert_id: a.id, edited_by: user.id, updated_at: new Date().toISOString(),
      title_fr: diff(f.title_fr, a.title_fr), hazard_fr: diff(f.hazard_fr, a.hazard_fr), description_fr: diff(f.description_fr, a.description_fr),
      sector: f.sector === a.sector ? null : f.sector, risk_level: f.risk_level === a.risk_level ? null : f.risk_level,
      publication_status: f.publication_status === a.publication_status ? null : f.publication_status,
    };
    const { error } = await supabase.from('alert_overrides').upsert(payload, { onConflict: 'alert_id' });
    setBusy(false);
    if (error) setErr(error.message); else onSaved('Modification enregistrée. Les données d’origine sont conservées.');
  };
  const reset = async () => {
    if (!window.confirm('Supprimer les corrections manuelles de cette alerte ?')) return;
    const { error } = await supabase.from('alert_overrides').delete().eq('alert_id', a.id);
    if (error) setErr(error.message); else onSaved('Corrections supprimées : les valeurs automatiques sont rétablies.');
  };
  return (
    <div className="modal-back" role="dialog" aria-modal="true" aria-label="Modifier l’alerte"><div className="modal">
      <h2>Modifier l’alerte</h2>
      <p className="small muted">{a.title_original}<br />Les données reçues de l’autorité ne sont jamais modifiées : vos corrections s’y superposent.</p>
      <div className="field"><label>Titre (français)<input value={f.title_fr} onChange={set('title_fr')} /></label></div>
      <div className="field"><label>Danger (français)<textarea value={f.hazard_fr} onChange={set('hazard_fr')} /></label></div>
      <div className="field"><label>Description (français)<textarea value={f.description_fr} onChange={set('description_fr')} /></label></div>
      <div className="grid2">
        <div className="field"><label>Secteur<select value={f.sector} onChange={set('sector')}>{Object.entries(SECTORS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label></div>
        <div className="field"><label>Niveau de risque<select value={f.risk_level} onChange={set('risk_level')}>{Object.entries(RISKS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label></div>
        <div className="field"><label>Statut<select value={f.publication_status} onChange={set('publication_status')}><option value="published">Publiée</option><option value="unpublished">Dépubliée</option></select></label></div>
      </div>
      {err && <div className="error">{err}</div>}
      <div className="actions">
        <button className="btn" onClick={save} disabled={busy}>Enregistrer</button>
        <button className="btn ghost" onClick={onClose}>Annuler</button>
        {e.corrected && <button className="btn danger small" onClick={reset}>Supprimer mes corrections</button>}
      </div>
    </div></div>
  );
}

const EMPTY = { title: '', product_name: '', brand: '', manufacturer: '', model: '', country_origin: '', country_published: '', publication_date: '',
  sector: 'other', risk_level: 'medium', measure_type: 'recall', hazard: '', description: '', official_url: '', image_url: '' };

function Manual({ onClose, onSaved }) {
  const [f, setF] = useState(EMPTY); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false);
  const set = (k) => (ev) => setF({ ...f, [k]: ev.target.value });
  const save = async () => {
    if (!f.title.trim() || !f.official_url.trim()) { setErr('Le titre et le lien vers l’avis officiel sont obligatoires.'); return; }
    setBusy(true); setErr('');
    const id = crypto.randomUUID(); const n = (v) => v.trim() || null;
    const { error } = await supabase.from('alerts').insert({
      source_id: 'manual', source_record_id: id, title_original: f.title.trim(), title_fr: f.title.trim(),
      product_name: n(f.product_name), brand: n(f.brand), manufacturer: n(f.manufacturer), model: n(f.model),
      country_origin: n(f.country_origin), country_published: n(f.country_published.toUpperCase()), publication_date: f.publication_date || null,
      sector: f.sector, risk_level: f.risk_level, risk_level_basis: 'Niveau saisi manuellement par un administrateur GPA',
      hazard_original: n(f.hazard), hazard_fr: n(f.hazard), description_original: n(f.description), description_fr: n(f.description),
      measure_type: f.measure_type, official_url: f.official_url.trim(), image_url: n(f.image_url), original_language: 'fr',
      raw_data: { manual: true }, content_hash: `manual-${id}`, translation_status: 'not_needed', publication_status: 'published',
    });
    setBusy(false);
    if (error) setErr(error.message); else onSaved('Alerte ajoutée et publiée.');
  };
  const T = (k, label, extra = {}) => <div className="field"><label>{label}<input value={f[k]} onChange={set(k)} {...extra} /></label></div>;
  return (
    <div className="modal-back" role="dialog" aria-modal="true" aria-label="Ajouter une alerte"><div className="modal">
      <h2>Ajouter une alerte exceptionnelle</h2>
      <p className="small muted">Saisissez le texte en français. Indiquez toujours le lien vers l’avis officiel.</p>
      {T('title', 'Titre *')}{T('official_url', 'Lien vers l’avis officiel *', { type: 'url' })}
      <div className="grid2">
        {T('product_name', 'Produit')}{T('brand', 'Marque')}{T('manufacturer', 'Fabricant')}{T('model', 'Modèle ou référence')}
        {T('country_origin', 'Pays d’origine ou concerné')}{T('country_published', 'Pays de publication (code, ex. FR)', { maxLength: 2 })}
        {T('publication_date', 'Date de publication', { type: 'date' })}{T('image_url', 'Adresse de l’image', { type: 'url' })}
        <div className="field"><label>Secteur<select value={f.sector} onChange={set('sector')}>{Object.entries(SECTORS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label></div>
        <div className="field"><label>Niveau de risque<select value={f.risk_level} onChange={set('risk_level')}>{Object.entries(RISKS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label></div>
        <div className="field"><label>Mesure<select value={f.measure_type} onChange={set('measure_type')}>{Object.entries(MEASURES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label></div>
      </div>
      <div className="field"><label>Danger<textarea value={f.hazard} onChange={set('hazard')} /></label></div>
      <div className="field"><label>Description<textarea value={f.description} onChange={set('description')} /></label></div>
      {err && <div className="error">{err}</div>}
      <div className="actions"><button className="btn" onClick={save} disabled={busy}>Ajouter l’alerte</button><button className="btn ghost" onClick={onClose}>Annuler</button></div>
    </div></div>
  );
}

export default function AlertsAdmin({ user }) {
  const [q, setQ] = useState(''); const [draft, setDraft] = useState('');
  const [status, setStatus] = useState(''); const [page, setPage] = useState(1);
  const [n, setN] = useState(0); const [edit, setEdit] = useState(null); const [adding, setAdding] = useState(false);
  const [msg, setMsg] = useState(''); const [busy, setBusy] = useState('');

  const r = useAsync(async () => {
    let query = supabase.from('alerts').select('*, alert_overrides(*)', { count: 'exact' });
    const kw = clean(q);
    if (kw) query = query.or(['title_original', 'title_fr', 'product_name', 'brand', 'source_record_id'].map((c) => `${c}.ilike.%${kw}%`).join(','));
    if (status === 'pending') query = query.eq('translation_status', 'pending');
    if (status === 'unpublished') query = query.eq('publication_status', 'unpublished');
    const res = unwrap(await query.order('publication_date', { ascending: false }).order('id').range((page - 1) * SIZE, page * SIZE - 1));
    return { rows: res.data, count: res.count || 0 };
  }, [q, status, page, n]);

  const done = (m) => { setEdit(null); setAdding(false); setMsg(m); setN(n + 1); };
  const togglePublish = async (a) => {
    const e = effective(a); const next = e.publication_status === 'published' ? 'unpublished' : 'published';
    const { error } = await supabase.from('alert_overrides').upsert({
      alert_id: a.id, edited_by: user.id, updated_at: new Date().toISOString(),
      title_fr: one(a.alert_overrides)?.title_fr ?? null, hazard_fr: one(a.alert_overrides)?.hazard_fr ?? null,
      description_fr: one(a.alert_overrides)?.description_fr ?? null, sector: one(a.alert_overrides)?.sector ?? null,
      risk_level: one(a.alert_overrides)?.risk_level ?? null, publication_status: next === a.publication_status ? null : next,
    }, { onConflict: 'alert_id' });
    if (error) setMsg(`Erreur : ${error.message}`); else done(next === 'unpublished' ? 'Alerte dépubliée.' : 'Alerte republiée.');
  };
  const exp = (fn, label) => async () => { setBusy(label); setMsg(''); try { await fn(); } catch (e) { setMsg(`Export impossible : ${e.message}`); } setBusy(''); };

  return (
    <>
      <div className="actions" style={{ marginBottom: '1rem' }}>
        <form className="actions" onSubmit={(e) => { e.preventDefault(); setPage(1); setQ(draft); }}>
          <input style={{ width: '16rem', marginTop: 0 }} placeholder="Titre, produit, marque, identifiant" value={draft} onChange={(e) => setDraft(e.target.value)} aria-label="Rechercher" />
          <select style={{ width: 'auto', marginTop: 0 }} value={status} onChange={(e) => { setPage(1); setStatus(e.target.value); }} aria-label="Filtrer">
            <option value="">Toutes</option><option value="unpublished">Dépubliées</option><option value="pending">Traduction en attente</option>
          </select>
          <button className="btn small">Rechercher</button>
        </form>
        <span style={{ flex: 1 }} />
        <button className="btn ghost small" onClick={() => setAdding(true)}>Ajouter une alerte</button>
        <button className="btn ghost small" disabled={!!busy} onClick={exp(exportCsv, 'csv')}>{busy === 'csv' ? 'Export…' : 'Exporter en CSV'}</button>
        <button className="btn ghost small" disabled={!!busy} onClick={exp(exportXlsx, 'xlsx')}>{busy === 'xlsx' ? 'Export…' : 'Exporter en Excel'}</button>
      </div>
      {msg && <div className="callout">{msg}</div>}
      {r.error && <div className="error">{r.error}</div>}
      {r.loading ? <p>Chargement…</p> : (
        <>
          <div className="tablewrap"><table>
            <thead><tr><th>Date</th><th>Titre</th><th>Source</th><th>Secteur</th><th>Risque</th><th>Statut</th><th></th></tr></thead>
            <tbody>{r.data.rows.map((a) => { const e = effective(a); return (
              <tr key={a.id}>
                <td>{fmtDate(a.publication_date)}</td>
                <td style={{ maxWidth: '26rem' }}>{e.title_fr || titleOf(a)}{e.corrected && <span className="small muted"> (corrigée)</span>}{a.translation_status === 'pending' && <span className="small muted"> (non traduite)</span>}</td>
                <td>{a.source_id}</td><td>{sectorLabel(e.sector)}</td><td>{riskLabel(e.risk_level)}</td>
                <td>{e.publication_status === 'published' ? 'Publiée' : <b>Dépubliée</b>}</td>
                <td><div className="actions">
                  <button className="btn ghost small" onClick={() => setEdit(a)}>Modifier</button>
                  <button className="btn ghost small" onClick={() => togglePublish(a)}>{e.publication_status === 'published' ? 'Dépublier' : 'Republier'}</button>
                  {a.official_url && <a className="small" href={a.official_url} target="_blank" rel="noopener noreferrer">Avis</a>}
                </div></td>
              </tr>); })}
              {!r.data.rows.length && <tr><td colSpan="7">Aucune alerte.</td></tr>}</tbody>
          </table></div>
          <Pager page={page} total={r.data.count} size={SIZE} onChange={setPage} />
        </>
      )}
      {edit && <Edit a={edit} user={user} onClose={() => setEdit(null)} onSaved={done} />}
      {adding && <Manual onClose={() => setAdding(false)} onSaved={done} />}
    </>
  );
}
