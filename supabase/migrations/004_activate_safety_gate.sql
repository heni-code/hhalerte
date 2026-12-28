-- À exécuter UNIQUEMENT après un premier test réussi du connecteur Safety Gate (collecte manuelle sur GitHub).
update public.sources set
  active = true,
  source_type = 'file',
  api_url = 'https://ec.europa.eu/safety-gate-alerts/api/download/weeklyReport/list/xml/en',
  license_note = 'Rapports hebdomadaires XML de la Commission européenne. Licence indiquée sur data.europa.eu : CC0 1.0 (à confirmer avant diffusion).',
  limitations = 'Produits non alimentaires. Publication hebdomadaire (le vendredi) : un avis peut apparaître avec plusieurs jours de retard. Le pays affiché est le pays notifiant.'
where id = 'safety_gate';
