import { Link } from 'react-router-dom';
import { configured, supabase, unwrap } from '../supabase.js';
import { useAsync } from '../hooks.js';
import { countryName, fmtDateTime } from '../labels.js';
import { SITE } from '../config.js';

const TYPES = { api: 'API officielle', file: 'Fichier de données officiel', rss: 'Flux RSS', scraping: 'Lecture de pages web' };

// Secteurs couverts par chaque organisme (repérés par son nom).
const SECTEURS = [
  [/CPSC/i, 'Produits de consommation'],
  [/FDA/, 'Alimentaire, médicaments, dispositifs médicaux'],
  [/NHTSA/, 'Véhicules, pneus, équipements, sièges auto'],
  [/ACCC|Australia/i, 'Produits de consommation'],
  [/Safety Gate/i, 'Produits non alimentaires'],
  [/Canada/i, 'Alimentaire, consommation, santé, véhicules'],
  [/OECD/i, 'Produits de consommation'],
  [/RappelConso/i, 'Alimentaire et non alimentaire'],
  [/OPSS/i, 'Produits de consommation'],
  [/New Zealand/i, 'Produits de consommation'],
  [/METI/, 'Produits industriels et de consommation'],
  [/SAMR/, 'Produits défectueux'],
  [/NITE/, 'Accidents et risques liés aux produits'],
];

// Affichées même si elles ne sont pas encore dans la base.
const AUTRES = [
  ['oecd', 'OECD GlobalRecalls', 'INT', 'https://globalrecalls.oecd.org/'],
  ['rappelconso', 'RappelConso', 'FR', 'https://rappel.conso.gouv.fr/'],
  ['opss', 'OPSS Product Safety', 'GB', 'https://www.gov.uk/product-safety-alerts-reports-recalls'],
  ['nz_recalls', 'Product Recalls New Zealand', 'NZ', 'https://www.recalls.govt.nz/'],
  ['meti', 'METI – Product Recall Information', 'JP', 'https://www.meti.go.jp/english/policy/economy/consumer/recall_info.html'],
  ['samr', 'SAMR – Defective Product Recall Center', 'CN', 'https://www.samrdprc.org.cn/'],
  ['nite', 'NITE', 'JP', 'https://www.nite.go.jp/english/'],
].map(([id, name, country, website]) => ({ id, name, country, website }));

export function Sources() {
  const r = useAsync(async () => {
    if (!configured) return [];
    const list = unwrap(await supabase.from('sources').select('*').neq('id', 'manual').order('name')).data;
    const all = [...list, ...AUTRES.filter((n) => !list.some((x) => x.id === n.id))];
    const full = await Promise.all(all.map(async (x) => {
      const q = unwrap(await supabase.from('public_alerts').select('publication_date,collection_date', { count: 'exact' })
        .eq('source_id', x.id).order('collection_date', { ascending: false }).limit(1));
      const count = q.count || 0;
      return { ...x, count, updated: x.last_successful_collection || q.data[0]?.collection_date, on: x.active || count > 0 };
    }));
    return full.sort((a, b) => b.count - a.count);
  }, []);
  const list = r.data || [];
  return (
    <>
      <h1>Sources officielles</h1>
      <p className="full">GPA ne publie que des avis émis par des autorités ou organismes officiels, sans agrégateur privé. <b>La couverture est partielle</b> et ne constitue pas une couverture mondiale exhaustive.</p>
      {r.error && <div className="error">{r.error}</div>}
      {r.loading ? <p className="muted">Chargement…</p> : <p><b>{list.filter((x) => x.on).length}</b> sources actives sur {list.length}</p>}
      <div className="tablewrap"><table>
        <thead><tr><th>Source</th><th>Pays</th><th>Accès</th><th>État</th><th>Alertes</th><th>Secteurs concernés</th><th>Dernière actualisation</th></tr></thead>
        <tbody>{list.map((x) => (
          <tr key={x.id}>
            <td><a href={x.website} target="_blank" rel="noopener noreferrer">{x.name}</a></td>
            <td>{x.country === 'INT' ? 'International' : countryName(x.country)}</td>
            <td>{TYPES[x.source_type] || '—'}</td>
            <td><span className={`tag ${x.on ? 'low' : 'none'}`}>{x.on ? 'Active' : 'Pas encore collectée'}</span></td>
            <td><b>{x.count}</b></td>
            <td>{SECTEURS.find(([re]) => re.test(x.name))?.[1] || '—'}</td>
            <td>{x.updated ? fmtDateTime(x.updated) : '—'}</td>
          </tr>))}</tbody>
      </table></div>
    </>
  );
}

export function Methodology() {
  return (
    <>
      <h1>Méthodologie</h1>
      <style>{`.method{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,22rem),1fr));gap:1rem}
.method section{background:var(--surface);border:1px solid var(--rule);border-top:3px solid var(--ink);border-radius:6px;padding:1.1rem 1.25rem}
.method p{max-width:none}
.method h2{margin:.25rem 0 .5rem;font-size:1.15rem}
.method ul{padding-left:0;list-style:none}`}</style>
      <div className="method">
      <section>
      <h2>Collecte</h2>
      <p>Un programme interroge automatiquement chaque source officielle toutes les 6 heures. Chaque source est traitée séparément : la panne de l’une n’empêche pas les autres. Le contenu brut reçu est conservé tel quel, avec le lien vers l’avis officiel et la date de collecte.</p>
      </section>
      <section>
      <h2>Traduction</h2>
      <p>Les titres, dangers et descriptions rédigés en anglais sont traduits en français par un moteur de traduction automatique. Ces traductions peuvent comporter des erreurs. Le texte original reste toujours consultable sur chaque fiche. Tant que la traduction n’est pas disponible, le texte original est affiché.</p>
      </section>
      <section>
      <h2>Classement par secteur</h2>
      <p>Le secteur est attribué automatiquement à partir de mots-clés présents dans le titre, le produit et la description, selon 15 catégories. Il peut être inexact ; une correction manuelle est possible et n’efface jamais la donnée d’origine.</p>
      </section>
      <section>
      <h2>Niveau de risque GPA</h2>
      <p>Les trois niveaux (élevé, moyen, faible) sont attribués par des règles automatiques fondées sur les termes de danger décrits par la source : par exemple « incendie » ou « étranglement » donnent un niveau élevé, « coupure » ou « brûlure » un niveau moyen. <b>Il s’agit d’une classification indicative de GPA, et non d’une évaluation de l’autorité d’origine.</b> La règle appliquée est indiquée sur chaque fiche.</p>
      <ul>
        <li><span className="tag high">Risque élevé</span> Termes de danger graves, par exemple « incendie » ou « étranglement ».</li>
        <li><span className="tag medium">Risque moyen</span> Par exemple « coupure » ou « brûlure ».</li>
        <li><span className="tag low">Risque faible</span> Niveau le plus bas du classement.</li>
      </ul>
      <p>Une correction manuelle du niveau est possible.</p>
      </section>
      <section>
      <h2>Doublons</h2>
      <p>Une même alerte peut être publiée par plusieurs autorités. Le rapprochement automatique entre sources est en cours de développement ; les références de chaque autorité sont conservées.</p>
      </section>
      <section>
      <h2>Limites</h2>
      <p>GPA peut manquer une alerte ou présenter un retard. Les informations absentes de la source sont affichées « Non précisé » et ne sont jamais complétées. Pour toute décision de sécurité, consultez l’avis officiel via le lien de chaque fiche. Voir aussi les <Link to="/sources">sources collectées</Link>.</p>
      </section>
      </div>
    </>
  );
}

export function About() {
  return (
    <>
      <h1>À propos</h1>
      <p>Global Product Alerts est un service de veille qui centralise, en français, les rappels et alertes de produits dangereux ou non conformes publiés par les autorités de surveillance des marchés.</p>
      <p>Le site n’émet aucune alerte de sa propre initiative : il relaie des avis officiels et indique toujours leur origine. Consultez la <Link to="/methodologie">méthodologie</Link> pour connaître les limites du service.</p>
    </>
  );
}

export function Contact() {
  return (
    <>
      <h1>Contact</h1>
      <p>Pour signaler une erreur de traduction, de classement ou une alerte manquante, écrivez à : <b>{SITE.contactEmail}</b></p>
      <p>Merci d’indiquer le lien de la fiche concernée.</p>
    </>
  );
}

export function Legal() {
  return (
    <>
      <h1>Mentions légales et politique de confidentialité</h1>
      <div className="callout">Cette page contient des éléments à compléter par l’éditeur avant la mise en ligne publique, et doit être vérifiée au regard de la réglementation applicable.</div>
      <h2>Éditeur du site</h2>
      <p>{SITE.publisher}</p>
      <h2>Hébergement</h2>
      <p>Site hébergé par Cloudflare, Inc. ; base de données hébergée par Supabase. Le code et la collecte automatique utilisent GitHub.</p>
      <h2>Contenus et sources</h2>
      <p>Les informations proviennent d’autorités officielles, citées et liées sur chaque fiche. Leurs conditions de réutilisation s’appliquent. Les images des produits sont affichées depuis les sites des autorités. GPA décline toute responsabilité en cas d’erreur ou de retard ; l’avis officiel fait foi.</p>
      <h2>Données personnelles</h2>
      <p>Le site public ne demande aucun compte et ne dépose aucun cookie de suivi ni outil de mesure d’audience. Les images d’avis sont chargées depuis les serveurs des autorités, qui reçoivent alors l’adresse IP du visiteur. Les comptes d’administration utilisent un cookie technique d’authentification. Contact pour exercer vos droits : {SITE.contactEmail}</p>
    </>
  );
}
