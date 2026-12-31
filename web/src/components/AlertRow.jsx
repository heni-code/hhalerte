import { useState } from 'react';
import { Link } from 'react-router-dom';
import { countryName, fmtDate, riskLabel, riskType, sectorLabel, titleOf, val } from '../labels.js';

// Mise en page des lignes, gardée ici pour ne pas dépendre de styles.css.
const CSS = `
li.row{grid-template-columns:6px 7.5rem 9rem 7.5rem 8.5rem minmax(0,1fr)}
li.row.compact{grid-template-columns:6px 8rem minmax(0,1fr)}
li.row .source,li.row .origin,li.row .rtype{padding:.85rem 0;font-size:.9rem;overflow-wrap:anywhere}
li.row .source{font-weight:700}
li.row .origin small,li.row .rtype small{display:block;color:var(--muted)}
li.row .rtype b{font-weight:600}
li.row .body>*{grid-column:1}
li.row .hazard{font-size:.92rem;margin:.2rem 0;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
li.row .body>.hazard{display:-webkit-box}
li.row .body>.thumb{grid-column:2}
@media(max-width:700px){
  li.row,li.row.compact{grid-template-columns:6px minmax(0,1fr)}
  li.row .bar{grid-row:1/6;grid-column:1}
  li.row.compact .bar{grid-row:1/4}
  li.row .date,li.row .source,li.row .origin,li.row .rtype,li.row .body{grid-column:2}
  li.row .source,li.row .origin,li.row .rtype{padding:.15rem 0}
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
  return (
    <li className={compact ? 'row compact' : 'row'}>
      <span className={`bar ${a.risk_level || ''}`} aria-hidden="true" />
      <div className="date">{fmtDate(a.publication_date)}</div>
      {!compact && <div className="source">{a.source_name}</div>}
      {!compact && <div className="origin"><small>Pays d’origine</small>{a.country_origin?.length === 2 ? countryName(a.country_origin) : val(a.country_origin)}</div>}
      {!compact && <div className="rtype"><small>Type de risque</small><b>{riskType(a)}</b></div>}
      <div className="body">
        <h3><Link to={`/alerte/${a.id}`}>{titleOf(a)}</Link></h3>
        {a.image_url && imgOk && (
          <img className="thumb" src={a.image_url} alt="" loading="lazy" referrerPolicy="no-referrer" onError={() => setImgOk(false)} />
        )}
        <div className="meta"><b>{!/[\u4e00-\u9fff]/.test(a.product_name || '') && val(a.product_name)}</b>{a.brand ? ` — ${a.brand}` : ''}</div>
        {(a.hazard_fr || a.hazard_original) && <div className="hazard" title={a.hazard_fr || a.hazard_original}><b>Danger :</b> {a.hazard_fr || a.hazard_original}</div>}
        <div className="meta">
          <span className={`tag ${a.risk_level || 'none'}`}>Risque {riskLabel(a.risk_level).toLowerCase()}</span>{' '}
          {compact && <>{riskType(a) !== 'Non précisé' && <>{riskType(a)} · </>}</>}
          {sectorLabel(a.sector)} ({countryName(a.country_published)})
        </div>
      </div>
    </li>
  );
}
