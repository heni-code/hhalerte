import { Link, useParams } from 'react-router-dom';
import { useState } from 'react';
import { configured, supabase, unwrap } from '../supabase.js';
import { useAsync } from '../hooks.js';
import { countryName, fmtDate, fmtDateTime, measureLabel, riskLabel, riskType, sectorLabel, titleOf, val, NA } from '../labels.js';

export default function AlertDetail() {
  const { id } = useParams();
  const [tab, setTab] = useState('fr');
  const [imgOk, setImgOk] = useState(true);
  const r = useAsync(async () => {
    if (!configured) return null;
    const a = unwrap(await supabase.from('public_alerts').select('*').eq('id', id).maybeSingle()).data;
    if (!a) return null;
    const srcs = unwrap(await supabase.from('public_alert_sources').select('*').eq('alert_id', id)).data;
    return { a, srcs };
  }, [id], { key: `alert:${id}` });

  if (r.loading) return <p className="muted">Chargement…</p>;
  if (r.error) return <div className="error">Erreur de chargement : {r.error}</div>;
  if (!r.data) return <><h1>Alerte introuvable</h1><p>Cette alerte n’existe pas ou a été dépubliée. <Link to="/alertes">Voir toutes les alertes</Link></p></>;
  const { a, srcs } = r.data;
  const pending = a.translation_status === 'pending';
  const frTitle = a.title_fr || a.title_original;
  const frHazard = a.hazard_fr || a.hazard_original;
  const frDesc = a.description_fr || a.description_original;
  const others = srcs.filter((s) => s.source_id !== a.source_id);

  return (
    <article>
      <p className="small"><Link to="/alertes">← Toutes les alertes</Link></p>
      <h1>{frTitle}</h1>
      <p className="muted">
        <span className={`tag ${a.risk_level || 'none'}`}>Risque {riskLabel(a.risk_level).toLowerCase()} (classement GPA)</span>{' '}
        {sectorLabel(a.sector)} — publiée le {fmtDate(a.publication_date)} par {a.source_name}
      </p>
      {a.official_url && <p><a className="btn" href={a.official_url} target="_blank" rel="noopener noreferrer">Consulter l’avis officiel</a></p>}
      {a.image_url && imgOk && <img className="hero-img" src={a.image_url} alt={`Image du produit : ${val(a.product_name)}`} referrerPolicy="no-referrer" onError={() => setImgOk(false)} />}
      <dl className="facts">
        <dt>Produit</dt><dd>{val(a.product_name)}</dd>
        <dt>Marque</dt><dd>{val(a.brand)}</dd>
        <dt>Fabricant</dt><dd>{val(a.manufacturer)}</dd>
        <dt>Modèle ou référence</dt><dd>{val(a.model)}</dd>
        <dt>Pays d’origine ou concerné</dt><dd>{val(a.country_origin)}</dd>
        <dt>Pays de publication</dt><dd>{countryName(a.country_published)}</dd>
        <dt>Organisme à l’origine</dt><dd>{val(a.source_name)}</dd>
        <dt>Date de publication</dt><dd>{fmtDate(a.publication_date)}</dd>
        <dt>Date de collecte par GPA</dt><dd>{fmtDateTime(a.collection_date)}</dd>
        <dt>Type de risque</dt><dd>{riskType(a)}</dd>
        <dt>Mesure</dt><dd>{measureLabel(a.measure_type)}{a.measure_detail ? ` — ${a.measure_detail}` : ''}</dd>
      </dl>

      <h2>Danger</h2>
      <p>{frHazard || NA}</p>
      <h2>Description</h2>
      <p style={{ whiteSpace: 'pre-line' }}>{frDesc || NA}</p>
      {a.risk_level_basis && <div className="callout"><b>Niveau de risque GPA : </b>classification indicative et automatique, qui n’est pas une évaluation de l’autorité d’origine. {a.risk_level_basis.replace(/\s*— Type de risque officiel : .+$/, '')}.</div>}

      <h2>Texte de l’avis</h2>
      <div className="tabs" role="tablist">
        <button role="tab" aria-selected={tab === 'fr'} onClick={() => setTab('fr')}>Traduction française</button>
        <button role="tab" aria-selected={tab === 'orig'} onClick={() => setTab('orig')}>Texte original ({a.original_language || '?'})</button>
      </div>
      <div className="textbox" role="tabpanel">
        {tab === 'fr' ? (
          <>
            {pending && <div className="callout" style={{ marginTop: 0 }}>Traduction automatique en attente : le texte original est affiché en attendant.</div>}
            <b>{frTitle}</b>{'\n\n'}{frHazard ? `${frHazard}\n\n` : ''}{frDesc || ''}
            {!pending && a.original_language !== 'fr' && <div className="small muted" style={{ marginTop: '1rem' }}>Traduction automatique : en cas de doute, reportez-vous au texte original et à l’avis officiel.</div>}
          </>
        ) : (
          <><b>{a.title_original}</b>{'\n\n'}{a.hazard_original ? `${a.hazard_original}\n\n` : ''}{a.description_original || ''}</>
        )}
      </div>

      {others.length > 0 && (
        <>
          <h2 style={{ marginTop: '1.5rem' }}>Également publiée par</h2>
          <ul>{others.map((s) => <li key={s.source_id}>{s.source_name}{s.official_url && <> — <a href={s.official_url} target="_blank" rel="noopener noreferrer">avis officiel</a></>}</li>)}</ul>
        </>
      )}
    </article>
  );
}
