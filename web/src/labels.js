export const NA = 'Non précisé';
export const SECTORS = {
  toys_childcare: 'Jouets et articles de puériculture',
  electrical_electronics: 'Produits électriques et électroniques',
  appliances: 'Appareils électroménagers',
  vehicles: 'Véhicules et équipements automobiles',
  machinery: 'Machines et équipements industriels',
  chemicals: 'Produits chimiques',
  cosmetics: 'Produits cosmétiques et d’hygiène',
  food: 'Produits alimentaires',
  supplements: 'Compléments alimentaires',
  medical_devices: 'Dispositifs médicaux',
  textiles: 'Articles textiles et habillement',
  furniture_household: 'Meubles et articles ménagers',
  ppe: 'Équipements de protection individuelle',
  sports_leisure: 'Articles de sport et de loisirs',
  other: 'Autres produits',
};
export const RISKS = { high: 'Élevé', medium: 'Moyen', low: 'Faible' };
export const MEASURES = { recall: 'Rappel', withdrawal: 'Retrait', ban: 'Interdiction', warning: 'Avertissement' };
export const sectorLabel = (k) => SECTORS[k] || (k ? k : NA);
export const riskLabel = (k) => RISKS[k] || NA;
export const measureLabel = (k) => MEASURES[k] || (k ? k : NA);
export const val = (v) => (v === null || v === undefined || String(v).trim() === '' ? NA : v);
export const fmtDate = (d) => (d ? new Date(d.length <= 10 ? d + 'T00:00:00' : d).toLocaleDateString('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' }) : NA);
export const fmtDateTime = (d) => (d ? new Date(d).toLocaleString('fr-FR', { dateStyle: 'medium', timeStyle: 'short' }) : '—');
let dn = null;
export function countryName(code) {
  if (!code) return NA;
  if (code === 'EU') return 'Union européenne';
  try { dn = dn || new Intl.DisplayNames(['fr'], { type: 'region' }); return dn.of(code) || code; } catch { return code; }
}
export const titleOf = (a) => a.title_fr || a.title_original || NA;

// ── Type de risque : catégorie de danger déduite automatiquement du texte du danger (puis du titre). Indicatif. ──
const plain = (s) => String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
const RISK_TYPES = [
  ['Allergène non déclaré', /allerg|undeclared|non declare/],
  ['Contamination / microbiologique', /listeri|salmonel|e\.? ?coli|escherichia|cronobacter|bacteri|microb|botulis|staphylo|norovirus|clostridi|moisissure|\bmou?ld\b|contaminat/],
  ['Corps étranger', /corps etranger|foreign (body|object|material)|morceaux? de (verre|plastique|metal)|\bglass\b|fragment/],
  ['Étouffement / ingestion', /etouff|etrangl|suffoc|asphyx|\bchok|strangul|ingest|avale|swallow|aimant|magnet|piles? bouton|button batter/],
  ['Choc électrique', /electrocut|choc electri|electric shock|court-?circuit|decharge electri|isolation electri|electrical (hazard|shock)/],
  ['Incendie / explosion', /incendi|depart de feu|\bfeu\b|\bfire\b|surchauff|echauff|overheat|inflamm|flamm|ignit|explos|combust|thermal runaway|emballement/],
  ['Brûlure', /brulur|\bburns?\b|scald|ebouillant/],
  ['Sécurité routière', /accident|collision|\bcrash|frein|brake|airbag|steering|perte de controle|loss of control|conduite/],
  ['Environnement', /environnement|environment|pollu|ozone|ecosysteme|biodivers|dechet/],
  ['Chimique / toxique', /chimi|toxi|plomb|\blead\b|cadmium|nickel|phtalat|phthalat|\bcmr\b|carcinog|poison|empoisonn|substance|solvant|benzene|formaldehy|mercur|irritation/],
  ['Blessure / chute', /blessur|coupur|lacerat|chute|tomb|ecrasement|pincement|fractur|injur|\bcuts?\b|\bfalls?\b|tip.?over|bascul|crush|pinch|entrap|coince|trauma/],
  ['Audition / vision', /auditi|hearing|\bvision\b|\bvue\b|\boeil\b|\byeux\b|\beyes?\b/],
  ['Santé / dispositif médical', /sterilit|efficacite|dosage|posologie|effets? indesirable|implant|pacemaker|dispositif medical/],
];
const typeOf = (text) => { const t = plain(text); const hit = RISK_TYPES.find(([, rx]) => rx.test(t)); return hit ? hit[0] : null; };
export function riskType(a) {
  // Type de risque officiel (Safety Gate), transmis par le collecteur dans risk_level_basis
  const official = /Type de risque officiel : (.+?)\s*$/.exec(a.risk_level_basis || '');
  if (official) return official[1];
  const hazard = a.hazard_fr || a.hazard_original;
  return typeOf(hazard) || typeOf(`${a.title_fr || ''} ${a.title_original || ''}`) || (hazard ? 'Autre danger' : NA);
}
