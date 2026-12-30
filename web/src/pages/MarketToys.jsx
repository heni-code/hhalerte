
import { useMemo, useState } from 'react';
import { supabase, configured, unwrap } from '../supabase.js';
import { useAsync } from '../hooks.js';
import { fmtDateTime } from '../labels.js';

const CSS = `
.market-intro{max-width:850px;margin-bottom:1.5rem}
.market-stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:1rem;margin:1.5rem 0}
.market-stat{background:var(--surface,#fff);border:1px solid var(--border,#ddd);border-radius:12px;padding:1rem}
.market-stat strong{display:block;font-size:1.7rem;margin-top:.35rem}
.market-filters{display:flex;flex-wrap:wrap;gap:.75rem;margin:1.25rem 0}
.market-filters input,.market-filters select{padding:.7rem;border:1px solid #ccc;border-radius:8px;min-width:180px}
.market-list{display:grid;gap:1rem;padding:0;list-style:none}
.market-item{border:1px solid var(--border,#ddd);border-radius:12px;padding:1rem}
.market-item h3{margin:.2rem 0 .6rem}
.market-meta{display:flex;flex-wrap:wrap;gap:.6rem;font-size:.88rem;color:var(--muted,#666)}
.market-status{display:inline-block;padding:.2rem .55rem;border-radius:20px;background:#eee;font-size:.8rem}
.market-empty{padding:1.5rem;border:1px dashed #aaa;border-radius:10px}
.market-link{display:inline-block;margin-top:.75rem}
`;

export default function MarketToys() {
  const [search, setSearch] = useState('');
  const [governorate, setGovernorate] = useState('');
  const [status, setStatus] = useState('');

  const result = useAsync(async () => {
    if (!configured) return [];

    const category = unwrap(
      await supabase
        .from('marketplace_categories')
        .select('id,category_name')
        .eq('category_code', 'TOY')
        .maybeSingle()
    ).data;

    if (!category) return [];

    return unwrap(
      await supabase
        .from('marketplace_listings')
        .select(`
          id,
          product_title,
          description,
          brand,
          price,
          currency,
          governorate,
          published_at,
          collected_at,
          original_url,
          review_status,
          confidence
        `)
        .eq('category_id', category.id)
        .order('collected_at', { ascending: false })
        .limit(500)
    ).data || [];
  }, [], { key: 'market:toys' });

  const listings = result.data || [];

  const governorates = useMemo(
    () => [...new Set(listings.map(x => x.governorate).filter(Boolean))].sort(),
    [listings]
  );

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();

    return listings.filter(x => {
      const matchesSearch = !q || [
        x.product_title,
        x.description,
        x.brand
      ].some(v => (v || '').toLowerCase().includes(q));

      const matchesGovernorate =
        !governorate || x.governorate === governorate;

      const matchesStatus =
        !status || x.review_status === status;

      return matchesSearch && matchesGovernorate && matchesStatus;
    });
  }, [listings, search, governorate, status]);

  const pending = listings.filter(x => x.review_status === 'pending').length;
  const validated = listings.filter(x => x.review_status === 'validated').length;

  return (
    <>
      <style>{CSS}</style>

      <h1>Veille du marché tunisien</h1>

      <div className="market-intro">
        <h2>Marché des jouets</h2>
        <p>
          Détection et analyse des annonces de jouets proposées à la vente
          sur les plateformes numériques en Tunisie.
        </p>
        <p className="small muted">
          Les informations présentées sont des éléments de veille commerciale.
          Elles ne constituent pas une évaluation officielle de conformité.
        </p>
      </div>

      <section className="market-stats" aria-label="Indicateurs">
        <div className="market-stat">
          <span className="muted">Annonces détectées</span>
          <strong>{listings.length}</strong>
        </div>
        <div className="market-stat">
          <span className="muted">À examiner</span>
          <strong>{pending}</strong>
        </div>
        <div className="market-stat">
          <span className="muted">Validées</span>
          <strong>{validated}</strong>
        </div>
      </section>

      <section>
        <div className="section-head">
          <h2>Annonces de jouets</h2>
          <span className="muted">{filtered.length} résultat(s)</span>
        </div>

        <div className="market-filters">
          <input
            type="search"
            placeholder="Rechercher un jouet ou une marque..."
            value={search}
            onChange={e => setSearch(e.target.value)}
            aria-label="Rechercher"
          />

          <select
            value={governorate}
            onChange={e => setGovernorate(e.target.value)}
            aria-label="Filtrer par gouvernorat"
          >
            <option value="">Tous les gouvernorats</option>
            {governorates.map(g => (
              <option key={g} value={g}>{g}</option>
            ))}
          </select>

          <select
            value={status}
            onChange={e => setStatus(e.target.value)}
            aria-label="Filtrer par statut"
          >
            <option value="">Tous les statuts</option>
            <option value="pending">À examiner</option>
            <option value="validated">Validées</option>
            <option value="excluded">Exclues</option>
          </select>
        </div>

        {result.loading ? (
          <p className="muted">Chargement des annonces...</p>
        ) : result.error ? (
          <div className="error">
            Impossible de charger les annonces : {result.error}
          </div>
        ) : filtered.length ? (
          <ul className="market-list">
            {filtered.map(item => (
              <li className="market-item" key={item.id}>
                <h3>{item.product_title || 'Annonce sans titre'}</h3>

                {item.description && <p>{item.description}</p>}

                <div className="market-meta">
                  {item.brand && <span>Marque : {item.brand}</span>}
                  {item.price != null && (
                    <span>Prix : {item.price} {item.currency || 'TND'}</span>
                  )}
                  {item.governorate && <span>{item.governorate}</span>}
                  <span className="market-status">
                    {item.review_status === 'pending'
                      ? 'À examiner'
                      : item.review_status === 'validated'
                        ? 'Validée'
                        : 'Exclue'}
                  </span>
                </div>

                <p className="small muted">
                  Collectée le : {fmtDateTime(item.collected_at)}
                </p>

                {item.original_url && (
                  <a
                    className="market-link"
                    href={item.original_url}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    Consulter l'annonce originale
                  </a>
                )}
              </li>
            ))}
          </ul>
        ) : (
          <div className="market-empty">
            <p>Aucune annonce de jouets enregistrée pour le moment.</p>
            <p className="small muted">
              Les annonces apparaîtront ici après la mise en place
              d'une source de collecte autorisée.
            </p>
          </div>
        )}
      </section>
    </>
  );
}
