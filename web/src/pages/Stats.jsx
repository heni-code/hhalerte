import { useState } from 'react';
import { configured, supabase, unwrap } from '../supabase.js';
import { useAsync } from '../hooks.js';
import { countryName, fmtDate, measureLabel, riskLabel, sectorLabel } from '../labels.js';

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

const DANGERS = {
  'Chimique': /chemic|chimique|cadmium|lead|plomb|phtha?lat|nickel|boron|bore\b|formald|bmhca|toxic|cancer/i,
  'Incendie': /\bfire\b|incendie|flamm|prend(re)? feu|départ de feu/i,
  'Choc électrique': /electric shock|électrocution|choc électrique/i,
  'Étouffement / étranglement': /chok|suffocat|strangul|asphyx|étouff|étrangl/i,
  'Brûlure': /\bburns?\b|brûlure/i,
  'Blessure': /injur|blessure|coupure|\bfall|chute|lacerat/i,
  'Microbiologique': /salmonel|list[eé]ri|bacteri|microb|e\. ?coli|moisissure|mould/i,
};
const SUBSTANCES = {
  'Cadmium': /cadmium/i, 'Plomb': /\blead\b(?! to)|plomb/i, 'Phtalates': /phtha?lat|\bDEHP\b|\bDBP\b|\bDIBP\b|\bBBP\b/i,
  'Nickel': /nickel/i, 'Bore': /\bbor(on|e)\b/i, 'BMHCA (lilial)': /BMHCA|lilial|butylphenyl/i, 'Formaldéhyde': /formald[eé]hyd/i,
  'Chrome VI': /chromium ?\(?VI|chrome ?\(?VI/i, 'Paraffines chlorées (SCCP)': /SCCP|chlorinated paraffin/i, 'Benzène': /\bbenz[eè]ne\b/i,
  'Méthanol': /m[eé]thanol/i, 'Nitrosamines': /nitrosamin/i, 'Amiante': /asbestos|amiante/i, 'HAP': /\bPAHs?\b|\bHAP\b/,
};
const MESURE = /(?:measured|mesuré)[^%]{0,50}?(\d[\d.,]*\s?(?:%|mg\/kg|ppm))/i;
const texte = (a) => [a.hazard_original, a.hazard_fr, a.title_original, a.hazard_original ? '' : a.description_original].join(' ');
const compter = (alerts, regles) => Object.entries(regles)
  .map(([key, rx]) => ({ key, rows: alerts.filter((a) => rx.test(texte(a))) }))
  .map((x) => ({ ...x, n: x.rows.length })).filter((x) => x.n).sort((a, b) => b.n - a.n);

function Dangers() {
  const [days, setDays] = useState(90);
  const [type, setType] = useState('Chimique');
  const [sub, setSub] = useState('');
  const r = useAsync(async () => {
    if (!configured) return [];
    const depuis = new Date(Date.now() - days * 86400000).toISOString().slice(0, 10);
    const page = (p) => supabase.from('public_alerts')
      .select('id,product_name,title_fr,title_original,publication_date,hazard_original,hazard_fr,description_original,source_name', p === 0 ? { count: 'exact' } : undefined)
      .gte('publication_date', depuis).order('publication_date', { ascending: false }).order('id').range(p * 1000, p * 1000 + 999);
    const first = unwrap(await page(0));                       // la première page donne le total...
    const pages = Math.min(10, Math.ceil((first.count || first.data.length) / 1000));
    const rest = await Promise.all(Array.from({ length: Math.max(0, pages - 1) }, (_, i) => page(i + 1).then(unwrap)));   // ...les autres arrivent en parallèle
    return [...first.data, ...rest.flatMap((x) => x.data)];
  }, [days], { key: `dangers:${days}` });
  const all = r.data || [];
  const types = compter(all, DANGERS);
  const rows = types.find((t) => t.key === type)?.rows || [];
  const subs = type === 'Chimique' ? compter(rows, SUBSTANCES) : [];
  const shown = subs.find((s) => s.key === sub)?.rows || rows;
  return (
    <>
      <p>
        <label>Période <select value={days} onChange={(e) => setDays(Number(e.target.value))}>
          <option value={30}>30 jours</option><option value={90}>90 jours</option><option value={365}>12 mois</option></select></label>{' '}
        <label>Type de danger <select value={type} onChange={(e) => { setType(e.target.value); setSub(''); }}>
          {Object.keys(DANGERS).map((k) => <option key={k}>{k}</option>)}</select></label>
      </p>
      {r.error && <div className="error">{r.error}</div>}
      {r.loading ? <p className="muted">Analyse en cours…</p> : (
        <>
          <p className="small muted">{nf(all.length)} alertes analysées{all.length >= 10000 ? ' (limite atteinte : les plus récentes)' : ''}. Détection automatique par mots-clés, à vérifier sur l’avis officiel. Une alerte peut compter dans plusieurs catégories.</p>
          <div className="h-grid">
            <Rank title="Part des alertes par type de danger" items={types.map((t) => ({ key: t.key, n: all.length, high: t.n }))} share />
            {type === 'Chimique' && <Rank title="Substances : part des alertes chimiques" items={subs.map((s) => ({ key: s.key, n: rows.length, high: s.n }))} share color="#7a4fa3" />}
          </div>
          <section className="h-card" style={{ overflowX: 'auto' }}>
            <h3>Produits concernés ({nf(shown.length)})</h3>
            {subs.length > 0 && <label>Substance <select value={sub} onChange={(e) => setSub(e.target.value)}>
              <option value="">Toutes</option>{subs.map((s) => <option key={s.key}>{s.key}</option>)}</select></label>}
            <table>
              <thead><tr><th>Date</th><th>Produit</th>{type === 'Chimique' && <><th>Substances</th><th>Teneur mesurée</th></>}<th>Danger</th><th>Source</th></tr></thead>
              <tbody>{shown.slice(0, 100).map((a) => (
                <tr key={a.id}>
                  <td>{fmtDate(a.publication_date)}</td>
                  <td><a href={`#/alerte/${a.id}`}>{a.product_name || a.title_fr || a.title_original}</a></td>
                  {type === 'Chimique' && <><td>{Object.keys(SUBSTANCES).filter((k) => SUBSTANCES[k].test(texte(a))).join(', ') || '—'}</td><td>{texte(a).match(MESURE)?.[1] || '—'}</td></>}
                  <td>{(a.hazard_fr || a.hazard_original || '—').slice(0, 160)}</td>
                  <td>{a.source_name}</td>
                </tr>))}</tbody>
            </table>
            {shown.length > 100 && <p className="small muted">Les 100 plus récents sont affichés.</p>}
          </section>
        </>
      )}
    </>
  );
}

const BLOCS = { risk: 'Niveaux de risque', months: 'Évolution par mois', sector: 'Secteurs', source: 'Sources', country: 'Pays', share: 'Risque élevé par secteur', measure: 'Types de mesure', brands: 'Marques' };

function General() {
  const stats = useAsync(async () => (configured ? unwrap(await supabase.rpc('get_public_stats')).data : null), [], { key: 'home:stats' });
  const [hidden, setHidden] = useState(() => { try { return JSON.parse(localStorage.getItem('gpa-stats')) || []; } catch { return []; } });
  const toggle = (k) => {
    const next = hidden.includes(k) ? hidden.filter((x) => x !== k) : [...hidden, k];
    setHidden(next);
    try { localStorage.setItem('gpa-stats', JSON.stringify(next)); } catch { /* stockage indisponible */ }
  };
  const s = stats.data;
  const on = (k) => !hidden.includes(k);
  if (stats.error) return <div className="error">{stats.error}</div>;
  if (!s) return <p className="muted">Chargement…</p>;
  return (
    <>
      <fieldset className="h-card"><legend>Choisir ce qui s’affiche</legend>
        {Object.entries(BLOCS).map(([k, l]) => <label key={k} style={{ display: 'inline-flex', gap: '.35rem', marginRight: '1rem' }}><input type="checkbox" style={{ width: 'auto' }} checked={on(k)} onChange={() => toggle(k)} />{l}</label>)}
      </fieldset>
      <div className="h-grid">
        {on('risk') && <Risk items={s.by_risk} />}
        {on('months') && <Months items={s.by_month} />}
        {on('sector') && <Rank title="Par secteur" items={s.by_sector.slice(0, 8)} label={sectorLabel} />}
        {on('source') && <Rank title="Par organisme source" items={s.by_source?.slice(0, 8)} />}
        {on('country') && <Rank title="Par pays de publication" items={s.by_country.slice(0, 8)} label={countryName} />}
        {on('share') && <Rank title="Part de risque élevé par secteur" items={s.sector_risk?.slice(0, 8)} label={sectorLabel} color="#b3261e" share />}
        {on('measure') && <Rank title="Type de mesure" items={s.by_measure} label={measureLabel} />}
        {on('brands') && <Rank title="Marques les plus citées" items={s.top_brands} />}
      </div>
    </>
  );
}

export default function Stats() {
  const [tab, setTab] = useState('general');
  return (
    <>
      <style>{CSS}</style>
      <h1>Statistiques</h1>
      <p>{[['general', 'Vue générale'], ['dangers', 'Analyse des dangers']].map(([k, l]) => <button key={k} type="button" className="btn" aria-pressed={tab === k} style={{ marginRight: '.5rem', textDecoration: tab === k ? 'underline' : 'none', fontWeight: tab === k ? 700 : 400 }} onClick={() => setTab(k)}>{l}</button>)}</p>
      {tab === 'general' ? <General /> : <Dangers />}
    </>
  );
}
