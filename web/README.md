# GPA — site public et administration

Application Vite + React (site statique) qui lit la base Supabase.

## Déploiement sur Cloudflare Pages (gratuit)
1. Exécuter `supabase/migrations/003_admin_and_stats.sql` dans Supabase > SQL Editor.
2. Cloudflare > Workers & Pages > Create > Pages > Connect to Git > dépôt `hhalerte`.
3. Réglages de build : Root directory `web` ; Build command `npm run build` ; Build output directory `dist`.
4. Variables d'environnement : `NODE_VERSION` = `20` ; `VITE_SUPABASE_URL` = URL du projet ; `VITE_SUPABASE_ANON_KEY` = clé *publishable* (jamais la clé secrète).
5. Compte admin : Supabase > Authentication > Users > Add user (e-mail + mot de passe, « Auto Confirm User »), puis SQL :
   `insert into admin_users (user_id) select id from auth.users where email = 'votre@email';`
6. Administration : `https://VOTRE-SITE.pages.dev/#/admin`

Avant mise en ligne publique, compléter `src/config.js` (éditeur, e-mail de contact).
Test local : `npm install && cp .env.example .env` (remplir) `&& npm run dev`.
