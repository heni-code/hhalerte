# Global Product Alerts (GPA) — Phase 2, étapes 1 à 3

Contenu actuel : base de données (SQL + RLS), collecteur Python, connecteur **CPSC**, classification, traduction EN→FR gratuite (Argos), workflow GitHub Actions toutes les 6 h. Le frontend arrive à l'étape 4.

## Ce qui est testé / non testé
- ✅ Testé hors ligne (`pytest`, 10 tests) : normalisation CPSC, classification, fenêtres de dates, déduplication de réponses, logique inserted/updated/ignored, journalisation d'erreur.
- ⚠️ **Non testé en réel** : appel à l'API CPSC, SQL sur un vrai projet Supabase, traduction Argos, workflow GitHub. Le fichier d'exemple `tests/fixtures/cpsc_sample.json` est écrit à la main d'après la documentation, **ce n'est pas une capture réelle**. Premier test réel = étape 3 ci-dessous.
- ⏳ FDA, Safety Gate, NHTSA, Health Canada, Australie : non développés (Phase 3). Ils sont désactivés dans `sources`.

## Installation
1. **Supabase** (gratuit) : créer un projet. Dans *SQL Editor*, exécuter `supabase/migrations/001_schema.sql` puis `002_seed_sources.sql`.
2. **Compte admin** : *Authentication > Users > Add user*, puis exécuter dans le SQL Editor :
   `insert into admin_users (user_id) select id from auth.users where email = 'votre@email';`
3. **GitHub** : créer un dépôt **public**, y pousser ce dossier. *Settings > Secrets and variables > Actions* : ajouter `SUPABASE_URL` et `SUPABASE_SERVICE_ROLE_KEY` (Supabase > Project Settings > API). Ne jamais mettre la clé `service_role` ailleurs.
4. **Test réel (dry-run, sans base)** en local : `cd collector && pip install -r requirements-dev.txt && python -m gpa.run --source cpsc --since 2026-12-01 --dry-run`
5. **Historique** : GitHub > Actions > *Collecte GPA* > Run workflow, `source=cpsc`, `since=2026-01-01`.
6. Ensuite le cron (toutes les 6 h) tourne seul ; la collecte est incrémentale (relit 3 jours de recouvrement).

## Points d'attention
- Sur un dépôt public, GitHub **désactive les workflows planifiés après 60 jours sans activité** dans le dépôt : un correctif (commit de maintien) sera ajouté en Phase 4.
- La première traduction télécharge le modèle Argos (quelques centaines de Mo) ; si elle échoue, les alertes sont publiées en version originale, marquées `pending`, et retraduites à la collecte suivante.
- Classification : règles de mots-clés (`collector/gpa/classify.py`), indicatives, justification stockée dans `risk_level_basis`.
- Dans `alerts`, le champ « country » de votre cahier des charges est scindé en `country_origin` (pays d'origine/concerné) et `country_published` (pays de l'autorité).
