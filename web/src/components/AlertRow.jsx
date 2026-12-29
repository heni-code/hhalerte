import { useState } from 'react';
import { Link } from 'react-router-dom';
import { countryName, fmtDate, riskLabel, sectorLabel, titleOf, val } from '../labels.js';

// Mise en page des lignes, gardée ici pour ne pas dépendre de styles.css.
const CSS = `
li.row{grid-template-columns:6px 8rem 10rem 8rem minmax(0,1fr)}
li.row .source,li.row .origin{padding:.85rem 0;font-size:.9rem;overflow-wrap:anywhere}
li.row .source{font-weight:700}
li.row .origin small{display:block;color:var(--muted)}
li.row .body>*{grid-column:1}
li.row .body>.thumb{grid-column:2}
@media(min-width:701px){li.row.compact{grid-template-columns:6px 8rem minmax(0,1fr)}}
@media(max-width:700px){
  li.row{grid-template-columns:6px minmax(0,1fr)}
  li.row .bar{grid-row:1/5;grid-column:1}
  li.row .date,li.row .source,li.row .origin,li.row .body{grid-column:2}
  li.row .source,li.row .origin{padding:.15rem 0}
  li.row .body{grid-template-columns:1fr}
  li.row .body>.thumb{grid-column:1;grid-row:auto}
}`;
if (typeof document !== 'undefined') {
  const style = document.createElement('style');
  style.textContent = CSS;
  document.head.appendChild(style);
}

export default function AlertRow({ a, compact = false }) {
  const [imgOk, setImgOk] = useState(true);
  if (compact) {
    // Variante de l'accueil : sans colonnes « source » ni « pays d'origine ».
    const title = titleOf(a);
    const has = (v) => v && title.toLowerCase().includes(String(v).toLowerCase());
    const prod = a.product_name && !has(a.product_name) ? a.product_name : null;
    const brand = a.brand && !has(a.brand) && !(prod || '').toLowerCase().includes(a.brand.toLowerCase()) ? a.brand : null;
    return (
      <li className="row compact">
        <span className={`bar ${a.risk_level || ''}`} aria-hidden="true" />
        <div className="date">{fmtDate(a.publication_date)}</div>
        <div className="body">
          <h3><Link to={`/alerte/${a.id}`}>{title}</Link></h3>
          {a.image_url && imgOk && (
            <img className="thumb" src={a.image_url} alt="" loading="lazy" decoding="async" width="72" height="72" referrerPolicy="no-referrer" onError={() => setImgOk(false)} />
          )}
          {(prod || brand) && <div className="meta"><b>{prod}</b>{prod && brand ? ' — ' : ''}{brand}</div>}
          <div className="meta">
            <span className={`tag ${a.risk_level || 'none'}`}>Risque {riskLabel(a.risk_level).toLowerCase()}</span>{' '}
            {sectorLabel(a.sector)} · publié en {countryName(a.country_published)}
          </div>
        </div>
      </li>
    );
  }
  return (
    <li className="row">
      <span className={`bar ${a.risk_level || ''}`} aria-hidden="true" />
      <div className="date">{fmtDate(a.publication_date)}</div>
      <div className="source">{a.source_name}</div>
      <div className="origin"><small>Pays d’origine</small>{a.country_origin?.length === 2 ? countryName(a.country_origin) : val(a.country_origin)}</div>
      <div className="body">
        <h3><Link to={`/alerte/${a.id}`}>{titleOf(a)}</Link></h3>
        {a.image_url && imgOk && (
          <img className="thumb" src={a.image_url} alt="" loading="lazy" referrerPolicy="no-referrer" onError={() => setImgOk(false)} />
        )}
        <div className="meta"><b>{val(a.product_name)}</b>{a.brand ? ` — ${a.brand}` : ''}</div>
        <div className="meta">
          <span className={`tag ${a.risk_level || 'none'}`}>Risque {riskLabel(a.risk_level).toLowerCase()}</span>{' '}
          {sectorLabel(a.sector)} ({countryName(a.country_published)})
        </div>
      </div>
    </li>
  );
}
