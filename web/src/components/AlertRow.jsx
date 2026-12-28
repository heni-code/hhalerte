import { useState } from 'react';
import { Link } from 'react-router-dom';
import { countryName, fmtDate, riskLabel, sectorLabel, titleOf, val } from '../labels.js';

export default function AlertRow({ a }) {
  const [imgOk, setImgOk] = useState(true);
  return (
    <li className="row">
      <span className={`bar ${a.risk_level || ''}`} aria-hidden="true" />
      <div className="date">{fmtDate(a.publication_date)}</div>
      <div className="body">
        <h3><Link to={`/alerte/${a.id}`}>{titleOf(a)}</Link></h3>
        {a.image_url && imgOk && (
          <img className="thumb" src={a.image_url} alt="" loading="lazy" referrerPolicy="no-referrer" onError={() => setImgOk(false)} />
        )}
        <div className="meta"><b>{val(a.product_name)}</b>{a.brand ? ` — ${a.brand}` : ''}</div>
        <div className="meta">Source : <span className="tag"><b>{a.source_name}</b></span></div>
        <div className="meta">
          <span className={`tag ${a.risk_level || 'none'}`}>Risque {riskLabel(a.risk_level).toLowerCase()}</span>{' '}
          {sectorLabel(a.sector)} ({countryName(a.country_published)})
        </div>
      </div>
    </li>
  );
}
