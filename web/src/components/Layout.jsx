
import { NavLink, Link, Outlet, useLocation } from 'react-router-dom';
import { useEffect } from 'react';
import { configured } from '../supabase.js';

export default function Layout() {
  const { pathname } = useLocation();
  const isMarket = pathname.startsWith('/market');

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);

  return (
    <>
      <header className="mast">
        <div className="wrap">
          <Link to="/" className="brand">
            Global Product Alerts
            <small>Rappels et alertes produits publiés par les autorités officielles</small>
          </Link>

          <nav aria-label="Navigation principale">
            <NavLink to="/" end>Accueil</NavLink>
            <NavLink to="/alertes">Toutes les alertes</NavLink>
            <NavLink to="/market/toys">Veille du marché tunisien</NavLink>
            <NavLink to="/sources">Sources officielles</NavLink>
            <NavLink to="/stats">Statistiques</NavLink>
            <NavLink to="/methodologie">Méthodologie</NavLink>
            <NavLink to="/a-propos">À propos</NavLink>
          </nav>
        </div>
      </header>

      <div className="notice">
        <div className="wrap">
          {isMarket
            ? "Les annonces commerciales détectées sont des informations de veille. Leur présence ne constitue pas une preuve de non-conformité du produit."
            : "Traductions automatiques et classification de risque indicatives de GPA : seul l’avis de l’autorité officielle fait foi. Chaque fiche renvoie vers cet avis."
          }
        </div>
      </div>

      <main className="wrap">
        {!configured && (
          <div className="error">
            Le site n’est pas encore relié à sa base de données
            (variables VITE_SUPABASE_URL et VITE_SUPABASE_ANON_KEY manquantes).
          </div>
        )}
        <Outlet />
      </main>

      <footer>
        <div className="wrap">
          <span>© Global Product Alerts — données issues des autorités officielles citées sur chaque fiche.</span>
          <nav aria-label="Pied de page">
            <Link to="/contact">Contact</Link>
            <Link to="/mentions-legales">Mentions légales et confidentialité</Link>
            <Link to="/admin">Administration</Link>
          </nav>
        </div>
      </footer>
    </>
  );
}
