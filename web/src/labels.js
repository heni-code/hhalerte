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
