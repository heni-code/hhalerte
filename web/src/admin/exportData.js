import { supabase, unwrap } from '../supabase.js';
import { sectorLabel, riskLabel, measureLabel, countryName } from '../labels.js';

export const one = (x) => (Array.isArray(x) ? x[0] : x) || null;
export function effective(a) {
  const o = one(a.alert_overrides);
  return {
    title_fr: o?.title_fr ?? a.title_fr, hazard_fr: o?.hazard_fr ?? a.hazard_fr, description_fr: o?.description_fr ?? a.description_fr,
    sector: o?.sector ?? a.sector, risk_level: o?.risk_level ?? a.risk_level,
    publication_status: o?.publication_status ?? a.publication_status, corrected: Boolean(o),
  };
}

async function fetchAll() {
  const rows = [];
  for (let from = 0; ; from += 1000) {
    const r = unwrap(await supabase.from('alerts').select('*, alert_overrides(*)').order('publication_date', { ascending: false }).order('id').range(from, from + 999)).data;
    rows.push(...r);
    if (r.length < 1000) break;
  }
  return rows;
}

const HEAD = ['Source', 'Identifiant source', 'Date de publication', 'Date de collecte', 'Titre (français)', 'Titre (original)', 'Produit', 'Marque',
  'Fabricant', 'Modèle', 'Pays d’origine', 'Pays de publication', 'Secteur', 'Risque GPA', 'Danger (français)', 'Danger (original)',
  'Mesure', 'Détail de la mesure', 'Statut', 'Corrigée à la main', 'Lien officiel'];

function toTable(rows) {
  return rows.map((a) => {
    const e = effective(a);
    return [a.source_id, a.source_record_id, a.publication_date, a.collection_date, e.title_fr, a.title_original, a.product_name, a.brand,
      a.manufacturer, a.model, a.country_origin, countryName(a.country_published), sectorLabel(e.sector), riskLabel(e.risk_level),
      e.hazard_fr, a.hazard_original, measureLabel(a.measure_type), a.measure_detail,
      e.publication_status === 'published' ? 'Publiée' : 'Dépubliée', e.corrected ? 'Oui' : 'Non', a.official_url].map((v) => v ?? '');
  });
}

function download(blob, name) {
  const u = URL.createObjectURL(blob); const l = document.createElement('a');
  l.href = u; l.download = name; l.click(); setTimeout(() => URL.revokeObjectURL(u), 1000);
}

export async function exportCsv() {
  const esc = (v) => `"${String(v).replace(/"/g, '""')}"`;
  const lines = [HEAD, ...toTable(await fetchAll())].map((r) => r.map(esc).join(','));
  download(new Blob(['\ufeff' + lines.join('\r\n')], { type: 'text/csv;charset=utf-8' }), 'gpa-alertes.csv');
}

export async function exportXlsx() {
  const XLSX = await import('xlsx');
  const ws = XLSX.utils.aoa_to_sheet([HEAD, ...toTable(await fetchAll())]);
  const wb = XLSX.utils.book_new();
  XLSX.utils.book_append_sheet(wb, ws, 'Alertes');
  XLSX.writeFile(wb, 'gpa-alertes.xlsx');
}
