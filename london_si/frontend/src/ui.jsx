import { useState } from 'react';
import { money, navigate, slug, useApp, useLocation } from './lib';

export function Link({ to, children, ...props }) {
  const go = (e) => {
    if (e.ctrlKey || e.metaKey) return;
    e.preventDefault();
    navigate(to);
  };
  return <a href={'/app' + to} onClick={go} {...props}>{children}</a>;
}

// uploaded photo -> bundled illustrative photo -> plain colour block
export function Photo({ src, fallback, alt, illustrative }) {
  const [step, setStep] = useState(0);
  const sources = [src, fallback && `/static/app/photos/${fallback}.jpg`].filter(Boolean);
  const current = sources[step];
  return (
    <div className="photo">
      {current && <img src={current} alt={alt} loading="lazy" onError={() => setStep(step + 1)} />}
      {illustrative && current && current !== src && <span className="tag">Illustrative photo</span>}
    </div>
  );
}

export function Nav() {
  const { user, logout } = useApp();
  const { path } = useLocation();
  const [open, setOpen] = useState(false);
  const item = (to, label) => (
    <Link to={to} className={path === to ? 'on' : ''}>{label}</Link>
  );
  return (
    <header className="nav">
      <div className="wrap">
        <Link to="/" className="brand">London <em>Student</em> Living</Link>
        <button className="btn ghost burger" aria-expanded={open} onClick={() => setOpen(!open)}>Menu</button>
        <nav className={'links' + (open ? ' open' : '')} onClick={() => setOpen(false)}>
          {item('/explore', 'Find a home')}
          {user?.isStudent && item('/account', 'My account')}
          {user && item('/dashboard', 'Dashboard')}
          {user?.isStaff && <a href="/">Staff workspace</a>}
          {user
            ? <a href="#" onClick={(e) => { e.preventDefault(); logout(); }}>Log out</a>
            : <>{item('/login', 'Log in')}<Link to="/register" className="btn">Join</Link></>}
        </nav>
      </div>
    </header>
  );
}

export function HomeCard({ home, active, onHover }) {
  const { favourites, toggleFavourite } = useApp();
  const saved = favourites.includes(home.id);
  const open = () => navigate(`/home/${home.residenceId}/${home.typeId}`);
  return (
    <article className={'card' + (active ? ' on' : '')} id={'card-' + home.id} onClick={open}
      onMouseEnter={() => onHover?.(home.id)}>
      <button className="heart" aria-pressed={saved} aria-label={saved ? 'Remove from saved' : 'Save this home'}
        onClick={(e) => { e.stopPropagation(); toggleFavourite(home.id); }}>{saved ? '♥' : '♡'}</button>
      <Photo src={home.photos[0]} fallback={`type-${home.type}`} alt={`${home.typeLabel} at ${home.name}`} illustrative />
      <div className="text">
        <div className="eyebrow">{home.borough}</div>
        <h3><Link to={`/home/${home.residenceId}/${home.typeId}`} onClick={(e) => e.stopPropagation()}>{home.name}</Link></h3>
        <div className="muted small">{home.typeLabel} · {home.privateBathroom ? 'private bathroom' : 'shared bathroom'}</div>
        <div className="tags">{home.amenities.slice(0, 3).map((a) => <span key={a}>{a}</span>)}</div>
        <span className="price">{money(home.weekly)}</span> <span className="muted small">a week</span>
        <div className="muted small">{home.freeRooms} room{home.freeRooms > 1 ? 's' : ''} free for your dates
          {home.distanceKm != null && ` · ${home.distanceKm} km to campus`}</div>
      </div>
    </article>
  );
}

export const Loading = () => (
  <div className="grid" aria-busy="true">{[1, 2, 3].map((i) => <div key={i} className="skeleton" />)}</div>
);
export const Problem = ({ text }) => <div className="notice bad" role="alert">{text}</div>;
export const areaPhoto = (name) => 'area-' + slug(name);

export function Footer() {
  return (
    <footer>
      <div className="wrap">
        <h3>A place to land. A city to explore.</h3>
        <p className="small">London Student Living is a fictional company built for a university project.
          Residences, prices and viewing times are demonstration data.
          {' '}<a href="/static/app/photos/credits.html">Photo credits</a></p>
      </div>
    </footer>
  );
}
