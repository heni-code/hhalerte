import { Link } from 'react-router-dom';
import { configured, supabase, unwrap } from '../supabase.js';
import { useAsync } from '../hooks.js';
import { countryName, fmtDateTime } from '../labels.js';
import { SITE } from '../config.js';

const TYPES = { api: 'API officielle', file: 'Fichier de données officiel', rss: 'Flux RSS', scraping: 'Lecture de pages web' };

export function Sources() {
  const r = useAsync(async () => (configured ? unwrap(await supabase.from('sources').select('*').neq('id', 'manual').order('active', { ascending: false }).order('name')).data : []), []);
  return (
    <>
      <h1>Sources officielles</h1>
      <p>GPA ne publie que des avis émis par des autorités ou organismes officiels, sans agrégateur privé. <b>La couverture est partielle</b> : elle se limite aux sources marquées « Active » ci-dessous et ne constitue pas une couverture mondiale exhaustive.</p>
      {r.error && <div className="error">{r.error}</div>}
      <div className="tablewrap"><table>
        <thead><tr><th>Source</th><th>Pays</th><th>Accès</th><th>État</th><th>Dernière collecte</th><th>Limites et licence</th></tr></thead>
        <tbody>{(r.data || []).map((s) => (
          <tr key={s.id}>
            <td><a href={s.website} target="_blank" rel="noopener noreferrer">{s.name}</a></td>
            <td>{countryName(s.country)}</td>
            <td>{TYPES[s.source_type] || s.source_type}</td>
            <td>{s.active ? <span className="status-ok">Active</span> : 'Pas encore collectée'}</td>
            <td>{s.active ? fmtDateTime(s.last_successful_collection) : '—'}</td>
            <td className="small">{[s.limitations, s.license_note].filter(Boolean).join(' ')}</td>
          </tr>))}</tbody>
      </table></div>
    </>
  );
}

export function Methodology() {
  return (
    <>
      <h1>Méthodologie</h1>
      <h2>Collecte</h2>
      <p>Un programme interroge automatiquement chaque source officielle toutes les 6 heures. Chaque source est traitée séparément : la panne de l’une n’empêche pas les autres. Le contenu brut reçu est conservé tel quel, avec le lien vers l’avis officiel et la date de collecte.</p>
      <h2>Traduction</h2>
      <p>Les titres, dangers et descriptions rédigés en anglais sont traduits en français par un moteur de traduction automatique. Ces traductions peuvent comporter des erreurs. Le texte original reste toujours consultable sur chaque fiche. Tant que la traduction n’est pas disponible, le texte original est affiché.</p>
      <h2>Classement par secteur</h2>
      <p>Le secteur est attribué automatiquement à partir de mots-clés présents dans le titre, le produit et la description, selon 15 catégories. Il peut être inexact ; une correction manuelle est possible et n’efface jamais la donnée d’origine.</p>
      <h2>Niveau de risque GPA</h2>
      <p>Les trois niveaux (élevé, moyen, faible) sont attribués par des règles automatiques fondées sur les termes de danger décrits par la source : par exemple « incendie » ou « étranglement » donnent un niveau élevé, « coupure » ou « brûlure » un niveau moyen. <b>Il s’agit d’une classification indicative de GPA, et non d’une évaluation de l’autorité d’origine.</b> La règle appliquée est indiquée sur chaque fiche.</p>
      <ul>
        <li><span className="tag high">Risque élevé</span> Termes de danger graves, par exemple « incendie » ou « étranglement ».</li>
        <li><span className="tag medium">Risque moyen</span> Par exemple « coupure » ou « brûlure ».</li>
        <li><span className="tag low">Risque faible</span> Niveau le plus bas du classement.</li>
      </ul>
      <p>Une correction manuelle du niveau est possible.</p>
      <h2>Doublons</h2>
      <p>Une même alerte peut être publiée par plusieurs autorités. Le rapprochement automatique entre sources est en cours de développement ; les références de chaque autorité sont conservées.</p>
      <h2>Limites</h2>
      <p>GPA peut manquer une alerte ou présenter un retard. Les informations absentes de la source sont affichées « Non précisé » et ne sont jamais complétées. Pour toute décision de sécurité, consultez l’avis officiel via le lien de chaque fiche. Voir aussi les <Link to="/sources">sources collectées</Link>.</p>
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
