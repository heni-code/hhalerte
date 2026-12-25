import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { configured, supabase } from '../supabase.js';
import Dashboard from './Dashboard.jsx';
import AlertsAdmin from './AlertsAdmin.jsx';
import SourcesLogs from './SourcesLogs.jsx';

function Login() {
  const [email, setEmail] = useState(''); const [pw, setPw] = useState('');
  const [err, setErr] = useState(''); const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setErr('');
    const { error } = await supabase.auth.signInWithPassword({ email, password: pw });
    if (error) setErr('Connexion refusée : vérifiez l’adresse e-mail et le mot de passe.');
    setBusy(false);
  };
  return (
    <div className="narrow">
      <h1>Administration</h1>
      <form onSubmit={submit}>
        <div className="field"><label>Adresse e-mail<input type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required /></label></div>
        <div className="field"><label>Mot de passe<input type="password" autoComplete="current-password" value={pw} onChange={(e) => setPw(e.target.value)} required /></label></div>
        {err && <div className="error">{err}</div>}
        <button className="btn" disabled={busy}>Se connecter</button>
      </form>
      <p className="small"><Link to="/">← Retour au site public</Link></p>
    </div>
  );
}

export default function AdminApp() {
  const [session, setSession] = useState(undefined);
  const [isAdmin, setIsAdmin] = useState(null);
  const [tab, setTab] = useState('dash');

  useEffect(() => {
    if (!configured) return;
    supabase.auth.getSession().then(({ data }) => setSession(data.session));
    const { data } = supabase.auth.onAuthStateChange((_e, s) => setSession(s));
    return () => data.subscription.unsubscribe();
  }, []);

  useEffect(() => {
    setIsAdmin(null);
    if (!session) return;
    supabase.from('admin_users').select('user_id').eq('user_id', session.user.id).maybeSingle()
      .then(({ data }) => setIsAdmin(Boolean(data)));
  }, [session]);

  if (!configured) return <div className="wrap"><div className="error">Base de données non configurée.</div></div>;
  if (session === undefined) return <div className="wrap"><p>Chargement…</p></div>;
  if (!session) return <div className="wrap"><Login /></div>;
  if (isAdmin === null) return <div className="wrap"><p>Vérification des droits…</p></div>;
  if (!isAdmin) return (
    <div className="wrap narrow">
      <h1>Accès refusé</h1>
      <p>Le compte {session.user.email} n’est pas autorisé à administrer GPA.</p>
      <button className="btn ghost" onClick={() => supabase.auth.signOut()}>Se déconnecter</button>
    </div>
  );

  const tabs = [['dash', 'Tableau de bord'], ['alerts', 'Alertes'], ['sources', 'Sources et collectes']];
  return (
    <>
      <header className="mast"><div className="wrap">
        <span className="brand">GPA — Administration</span>
        <nav><Link to="/">Site public</Link><a href="#/admin" onClick={(e) => { e.preventDefault(); supabase.auth.signOut(); }}>Se déconnecter ({session.user.email})</a></nav>
      </div></header>
      <main className="wrap">
        <div className="admin-nav" role="tablist">
          {tabs.map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}>{l}</button>)}
        </div>
        {tab === 'dash' && <Dashboard />}
        {tab === 'alerts' && <AlertsAdmin user={session.user} />}
        {tab === 'sources' && <SourcesLogs />}
      </main>
    </>
  );
}
