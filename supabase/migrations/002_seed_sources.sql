insert into public.sources (id, name, country, website, api_url, source_type, active, license_note, limitations) values
('cpsc','Consumer Product Safety Commission (CPSC)','US','https://www.cpsc.gov/Recalls','https://www.saferproducts.gov/RestWebServices/Recall','api',true,
 'Données du gouvernement fédéral américain (domaine public).','Produits de consommation uniquement (hors alimentaire, médicaments, véhicules).'),
('fda','Food and Drug Administration (FDA)','US','https://www.fda.gov/safety/recalls-market-withdrawals-safety-alerts','https://api.fda.gov','api',false,
 'À vérifier avant activation.','Connecteur non encore développé.'),
('safety_gate','Safety Gate (Commission européenne)','EU','https://ec.europa.eu/safety-gate-alerts/',null,'api',false,
 'Conditions de réutilisation de la Commission à vérifier.','Connecteur non encore développé.'),
('nhtsa','NHTSA','US','https://www.nhtsa.gov/recalls','https://www-odi.nhtsa.dot.gov/downloads/folders/Recalls/FLAT_RCL.zip','file',false,
 'Données du gouvernement fédéral américain.','Connecteur non encore développé.'),
('health_canada','Santé Canada – Rappels et avis de sécurité','CA','https://recalls-rappels.canada.ca/','https://recalls-rappels.canada.ca/sites/default/files/opendata-donneesouvertes/HCRSAMOpenData.json','file',false,
 'Licence du gouvernement ouvert – Canada (attribution requise).','Connecteur non encore développé.'),
('product_safety_au','Product Safety Australia (ACCC)','AU','https://www.productsafety.gov.au/recalls',null,'rss',false,
 'Conditions d''utilisation de l''ACCC à vérifier.','Connecteur non encore développé.')
on conflict (id) do nothing;
