import { lazy, Suspense } from 'react';
import { HashRouter, Routes, Route } from 'react-router-dom';
import Layout from './components/Layout.jsx';
import Home from './pages/Home.jsx';
import Alerts from './pages/Alerts.jsx';
import AlertDetail from './pages/AlertDetail.jsx';
import MarketToys from './pages/MarketToys.jsx';
import Stats from './pages/Stats.jsx';
import { Sources, Methodology, About, Contact, Legal } from './pages/Info.jsx';
const AdminApp = lazy(() => import('./admin/AdminApp.jsx'));

export default function App() {
  return (
    <HashRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/" element={<Home />} />
          <Route path="/alertes" element={<Alerts />} />
          <Route path="/alerte/:id" element={<AlertDetail />} />
          <Route path="/sources" element={<Sources />} />
          <Route path="/stats" element={<Stats />} />
          <Route path="/market/toys" element={<MarketToys />} />
          <Route path="/methodologie" element={<Methodology />} />
          <Route path="/a-propos" element={<About />} />
          <Route path="/contact" element={<Contact />} />
          <Route path="/mentions-legales" element={<Legal />} />
          <Route path="*" element={<p>Page introuvable. <a href="#/">Retour à l’accueil</a></p>} />
        </Route>
        <Route path="/admin" element={<Suspense fallback={<div className="wrap"><p>Chargement…</p></div>}><AdminApp /></Suspense>} />
      </Routes>
    </HashRouter>
  );
}
