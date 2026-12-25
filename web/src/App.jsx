import { HashRouter, Routes, Route } from 'react-router-dom';
import Layout from './components/Layout.jsx';
import Home from './pages/Home.jsx';
import Alerts from './pages/Alerts.jsx';
import AlertDetail from './pages/AlertDetail.jsx';
import { Sources, Methodology, About, Contact, Legal } from './pages/Info.jsx';
import AdminApp from './admin/AdminApp.jsx';

export default function App() {
  return (
    <HashRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/" element={<Home />} />
          <Route path="/alertes" element={<Alerts />} />
          <Route path="/alerte/:id" element={<AlertDetail />} />
          <Route path="/sources" element={<Sources />} />
          <Route path="/methodologie" element={<Methodology />} />
          <Route path="/a-propos" element={<About />} />
          <Route path="/contact" element={<Contact />} />
          <Route path="/mentions-legales" element={<Legal />} />
          <Route path="*" element={<p>Page introuvable. <a href="#/">Retour à l’accueil</a></p>} />
        </Route>
        <Route path="/admin" element={<AdminApp />} />
      </Routes>
    </HashRouter>
  );
}
