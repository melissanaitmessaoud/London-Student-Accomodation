import { useState } from 'react';
import { money, navigate, slug, useApp, useFetch, useLocation } from './lib';
import { GUIDES } from './guides';

export function Link({ to, children, ...props }) {
  const go = (e) => {
    if (e.ctrlKey || e.metaKey) return;
    e.preventDefault();
    navigate(to);
  };
  return <a href={'/app' + to} onClick={go} {...props}>{children}</a>;
}

// uploaded photo -> bundled illustrative photo(s) -> designed colour block
export function Photo({ src, fallback, alt, illustrative, eager }) {
  const [step, setStep] = useState(0);
  const sources = [src, ...[].concat(fallback || []).map((f) => `/static/app/photos/${f}.jpg`)].filter(Boolean);
  const current = sources[step];
  return (
    <div className={'photo' + (current ? '' : ' empty')}>
      {current
        ? <img key={current} src={current} alt={alt} loading={eager ? 'eager' : 'lazy'} onError={() => setStep((n) => n + 1)} />
        : <span className="photo-name" role="img" aria-label={alt}>{alt}</span>}
      {illustrative && current && current !== src && <span className="tag">Illustrative photo</span>}
    </div>
  );
}

// a navigation group that opens on click, hover or keyboard
function Dropdown({ label, id, open, setOpen, children }) {
  const shown = open === id;
  return (
    <div className="drop" onMouseEnter={() => window.matchMedia('(hover: hover) and (min-width: 961px)').matches && setOpen(id)}
      onMouseLeave={() => window.matchMedia('(hover: hover) and (min-width: 961px)').matches && setOpen(null)}
      onBlur={(e) => { if (!e.currentTarget.contains(e.relatedTarget)) setOpen((o) => (o === id ? null : o)); }}
      onKeyDown={(e) => { if (e.key === 'Escape') { setOpen(null); e.currentTarget.querySelector('button').focus(); } }}>
      <button type="button" aria-expanded={shown} onClick={(e) => {
        e.stopPropagation();
        // with a mouse, hover has already opened it: a click must not close it again
        setOpen(shown && !window.matchMedia('(hover: hover) and (min-width: 961px)').matches ? null : id);
      }}>{label}<span className="chevron" aria-hidden="true" /></button>
      {shown && <div className="drop-panel">{children}</div>}
    </div>
  );
}

export function Nav() {
  const { user, logout } = useApp();
  const { path } = useLocation();
  const meta = useFetch('meta/');
  const [open, setOpen] = useState(false);
  const [drop, setDrop] = useState(null);
  const close = () => { setOpen(false); setDrop(null); };
  const item = (to, label) => (
    <Link to={to} className={path === to ? 'on' : ''}>{label}</Link>
  );
  return (
    <header className="nav">
      <div className="wrap wide">
        <Link to="/" className="brand" onClick={(e) => { e.preventDefault(); close(); navigate('/'); }}>London <em>Student</em> Living</Link>
        <button className="btn ghost burger" aria-expanded={open} onClick={() => setOpen(!open)}>Menu</button>
        <nav className={'links' + (open ? ' open' : '')} onClick={(e) => { if (e.target.closest('a')) close(); }}>
          <Dropdown label="Homes" id="homes" open={drop} setOpen={setDrop}>
            <Link to="/explore">All homes on the map</Link>
            {meta.data?.types.map((t) => <Link key={t.value} to={'/explore?type=' + t.value}>{t.label}</Link>)}
          </Dropdown>
          <Dropdown label="Neighbourhoods" id="areas" open={drop} setOpen={setDrop}>
            {meta.data?.boroughs.map((b) => <Link key={b} to={'/explore?borough=' + encodeURIComponent(b)}>{b}</Link>)}
          </Dropdown>
          <Dropdown label="Student life" id="life" open={drop} setOpen={setDrop}>
            <Link to="/guides">All guides</Link>
            {GUIDES.map((g) => <Link key={g.slug} to={'/guides/' + g.slug}>{g.title}</Link>)}
          </Dropdown>
          <span className="links-gap" />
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
      <div className="wrap wide">
        <h3>A place to land. A city to explore.</h3>
        <div className="foot-links">
          <Link to="/explore">Find a home</Link><Link to="/guides">Student guides</Link>
          <Link to="/register">Create an account</Link><a href="/static/app/photos/credits.html">Photo credits</a>
        </div>
        <p className="small">London Student Living is a fictional company built for a university project.
          Residences, prices and viewing times are demonstration data.</p>
      </div>
    </footer>
  );
}
