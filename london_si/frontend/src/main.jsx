import { useCallback, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './styles.css';
import { api, App, navigate, useLocation } from './lib';
import { Footer, Link, Nav } from './ui';
import Home from './pages/Home';
import Explore from './pages/Explore';
import Listing from './pages/Listing';
import { Guide, Guides } from './pages/Guides';
import Viewing from './pages/Viewing';
import { Login, Register } from './pages/Auth';
import { Account, Apply, Dashboard } from './pages/Account';

function Page({ path, query }) {
  const [, first, a, b] = path.split('/');
  if (path === '/') return <Home />;
  if (first === 'explore') return <Explore query={query} />;
  if (first === 'home' && b) return <Listing residence={a} type={b} />;
  if (first === 'viewing' && b) return <Viewing residence={a} type={b} initialDay={query.get('day')} />;
  if (first === 'guides') return a ? <Guide slug={a} /> : <Guides />;
  if (first === 'apply' && b) return <Apply residence={a} type={b} arrival={query.get('arrival')} departure={query.get('departure')} />;
  if (first === 'login') return <Login next={query.get('next')} />;
  if (first === 'register') return <Register next={query.get('next')} />;
  if (first === 'account') return <Account />;
  if (first === 'dashboard') return <Dashboard />;
  return <div className="wrap section"><h2>This street does not exist.</h2><Link to="/explore" className="btn">Back to the homes</Link></div>;
}

function Root() {
  const location = useLocation();
  const [user, setUser] = useState(undefined);
  const [favourites, setFavourites] = useState([]);

  useEffect(() => { api('session/').then((d) => setUser(d.user)).catch(() => setUser(null)); }, []);
  useEffect(() => {
    if (user) api('favourites/').then((d) => setFavourites(d.favourites)).catch(() => {});
    else setFavourites([]);
  }, [user]);

  const toggleFavourite = useCallback((id) => {
    if (!user) { navigate('/login?next=/explore'); return; }
    api('favourites/', { id }).then((d) => setFavourites(d.favourites)).catch((e) => alert(e.message));
  }, [user]);
  const logout = () => api('logout/', {}).then(() => { setUser(null); navigate('/'); });

  if (user === undefined) return null;
  return (
    <App.Provider value={{ user, setUser, favourites, toggleFavourite, logout }}>
      <Nav />
      <main key={location.path + '?' + location.query}><Page {...location} /></main>
      <Footer />
    </App.Provider>
  );
}

createRoot(document.getElementById('root')).render(<Root />);
