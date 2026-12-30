import { useSearchParams } from 'react-router-dom';
import { useState } from 'react';
import { configured, supabase, unwrap } from '../supabase.js';
import { useAsync } from '../hooks.js';
import { SECTORS, RISKS, MEASURES, countryName } from '../labels.js';
import AlertRow from '../components/AlertRow.jsx';
import Pager from '../components/Pager.jsx';

const SIZE = 20;
const COLS = 'id,title_original,title_fr,product_name,brand,publication_date,sector,risk_level,source_name,country_published,country_origin,image_url,hazard_original,hazard_fr';
const clean = (s) => (s || '').replace(/[%,()*\\_]/g, ' ').trim();
const KEYS = ['q', 'product', 'brand', 'country', 'origin', 'source', 'sector', 'risk', 'measure', 'from', 'to'];

export default function Alerts() {
  const [sp, setSp] = useSearchParams();
  const f = Object.fromEntries(KEYS.map((k) => [k, sp.get(k) || '']));
  const page = Math.max(1, parseInt(sp.get('page') || '1', 10));
  const [draft, setDraft] = useState(f);

  const opts = useAsync(async () => {
    if (!configured) return { countries: [], sources: [], origins: [] };
    // Requêtes en parallèle ; la fonction légère get_filter_options (migration 007) remplace le calcul complet des statistiques.
    const [so, fo] = await Promise.all([
      supabase.from('sources').select('id,name').neq('id', 'manual').order('name').then(unwrap),
      supabase.rpc('get_filter_options').then((r) => (r.error ? null : r.data)),
    ]);
    let countries, origins;
    if (fo) { countries = fo.countries; origins = fo.origins; } else {   // repli tant que la migration 007 n'est pas exécutée
      const [st, or] = await Promise.all([
        supabase.rpc('get_public_stats').then(unwrap),
        supabase.from('public_alerts').select('country_origin').not('country_origin', 'is', null).order('publication_date', { ascending: false }).limit(1000).then(unwrap),
      ]);
      countries = st.data.by_country.map((c) => c.key).filter(Boolean);
      origins = [...new Set(or.data.map((x) => x.country_origin).filter(Boolean))].sort();
    }
    const ORDRE = ['safety_gate', 'rappelconso', 'oecd', 'opss', 'samr', 'cpsc', 'nhtsa', 'health_canada'];
    const rang = (x) => { const i = ORDRE.indexOf(x.id); return i < 0 ? ORDRE.length : i; };
    const sources = [...so.data].sort((x, y) => rang(x) - rang(y));
    return { origins, countries, sources };
  }, [], { key: 'alerts:opts' });

  const res = useAsync(async () => {
    if (!configured) return { rows: [], count: 0 };
    let q = supabase.from('public_alerts').select(COLS, { count: 'exact' });
    const kw = clean(f.q);
    if (kw) q = q.or(['title_fr', 'title_original', 'product_name', 'brand', 'hazard_fr', 'hazard_original'].map((c) => `${c}.ilike.%${kw}%`).join(','));
    if (clean(f.product)) q = q.ilike('product_name', `%${clean(f.product)}%`);
    if (clean(f.brand)) q = q.ilike('brand', `%${clean(f.brand)}%`);
    if (f.country) q = q.eq('country_published', f.country);
    if (clean(f.origin)) q = q.ilike('country_origin', `%${clean(f.origin)}%`);
    if (f.source) q = q.eq('source_id', f.source);
    if (f.sector) q = q.eq('sector', f.sector);
    if (f.risk) q = q.eq('risk_level', f.risk);
    if (f.measure) q = q.eq('measure_type', f.measure);
    if (f.from) q = q.gte('publication_date', f.from);
    if (f.to) q = q.lte('publication_date', f.to);
    const r = unwrap(await q.order('publication_date', { ascending: false }).order('id').range((page - 1) * SIZE, page * SIZE - 1));
    return { rows: r.data, count: r.count || 0 };
  }, [sp.toString()], { key: `alerts:${sp.toString()}`, keepPrevious: true });

  const apply = (e) => {
    e.preventDefault();
    const next = {};
    KEYS.forEach((k) => { if (draft[k]) next[k] = draft[k]; });
    setSp(next);
  };
  const reset = () => { setDraft(Object.fromEntries(KEYS.map((k) => [k, '']))); setSp({}); };
  const set = (k) => (e) => setDraft({ ...draft, [k]: e.target.value });
  const goto = (p) => { const n = Object.fromEntries(sp.entries()); n.page = String(p); setSp(n); };

  const Sel = ({ k, label, children }) => (
    <label>{label}<select value={draft[k]} onChange={set(k)}><option value="">Tous</option>{children}</select></label>
  );
  return (
    <>
      <h1>Toutes les alertes</h1>
      <form className="filters" onSubmit={apply} role="search">
        <label>Mot-clé<input value={draft.q} onChange={set('q')} placeholder="Titre, produit, danger…" /></label>
        <label>Produit<input value={draft.product} onChange={set('product')} /></label>
        <label>Marque<input value={draft.brand} onChange={set('brand')} /></label>
        <Sel k="country" label="Pays de publication">{(opts.data?.countries || []).map((c) => <option key={c} value={c}>{countryName(c)}</option>)}</Sel>
        <label>Pays d’origine<input list="origines" value={draft.origin} onChange={set('origin')} placeholder="Tous" /></label>
        <datalist id="origines">{(opts.data?.origins || []).map((o) => <option key={o} value={o} />)}</datalist>
        <Sel k="source" label="Organisme source">{(opts.data?.sources || []).map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</Sel>
        <Sel k="sector" label="Secteur">{Object.entries(SECTORS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Sel>
        <Sel k="risk" label="Niveau de risque GPA">{Object.entries(RISKS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Sel>
        <Sel k="measure" label="Type de mesure">{Object.entries(MEASURES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Sel>
        <label>Publiée à partir du<input type="date" value={draft.from} onChange={set('from')} /></label>
        <label>Publiée jusqu’au<input type="date" value={draft.to} onChange={set('to')} /></label>
        <div className="actions" style={{ alignSelf: 'end' }}>
          <button className="btn" type="submit">Rechercher</button>
          <button className="btn ghost" type="button" onClick={reset}>Réinitialiser</button>
        </div>
      </form>
      {res.error && <div className="error">Erreur de chargement : {res.error}</div>}
      {res.loading ? <p className="muted">Chargement…</p> : res.data?.rows.length ? (
        <div style={{ opacity: res.refreshing ? 0.5 : 1, transition: 'opacity .15s' }} aria-busy={res.refreshing}>
          <ul className="rows" style={{ borderTop: '2px solid var(--ink)' }}>{res.data.rows.map((a) => <AlertRow key={a.id} a={a} />)}</ul>
          <Pager page={page} total={res.data.count} size={SIZE} onChange={goto} />
        </div>
      ) : <p>Aucune alerte ne correspond à ces critères. Élargissez la période ou retirez un filtre.</p>}
    </>
  );
}
