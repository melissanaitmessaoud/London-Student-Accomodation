import { useState } from 'react';
import { money, navigate, useFetch } from '../lib';
import { areaPhoto, HomeCard, Link, Loading, Photo, Problem } from '../ui';
import { GUIDES } from '../guides';
import { GuideCard } from './Guides';

const STEPS = [
  ['Wander', 'Browse by neighbourhood, budget and campus. Keep the ones that make you pause.'],
  ['Step inside', 'Choose a viewing time from the slots our team has actually opened.'],
  ['Unpack', 'Apply, accept your room, sign your agreement and follow every payment in one place.'],
];

const cheapest = (list) => {
  const prices = list.map((h) => h.weekly).filter((n) => n != null);
  return prices.length ? Math.min(...prices) : null;
};

export default function Home() {
  const meta = useFetch('meta/');
  const homes = useFetch('homes/');
  const [search, setSearch] = useState({ borough: '', type: '', max: '', moveIn: '' });
  const set = (key) => (e) => setSearch({ ...search, [key]: e.target.value });
  const submit = (e) => {
    e.preventDefault();
    navigate('/explore?' + new URLSearchParams(Object.entries(search).filter(([, v]) => v)));
  };
  const all = homes.data?.homes || [];
  const from = cheapest(all);
  // featured: one home per residence first, so the row shows different streets
  const featured = [...new Map(all.map((h) => [h.residenceId, h])).values()].slice(0, 3);
  const boroughs = [...(meta.data?.boroughs || [])]
    .map((name) => ({ name, homes: all.filter((h) => h.borough === name) }))
    .sort((a, b) => b.homes.length - a.homes.length).slice(0, 5);

  return (
    <>
      <section className="hero">
        <Photo fallback="hero" alt="" eager />
        <div className="hero-word" aria-hidden="true">London</div>
        <div className="wrap wide hero-body">
          <div className="kicker">Student homes</div>
          <h1>Your next chapter starts somewhere in London.</h1>
          <p>Rooms and studios for students, in neighbourhoods worth getting lost in.</p>
        </div>
      </section>

      <div className="wrap">
        <form className="searchbar" onSubmit={submit}>
          <label>Where<select value={search.borough} onChange={set('borough')}>
            <option value="">Any neighbourhood</option>
            {meta.data?.boroughs.map((b) => <option key={b}>{b}</option>)}
          </select></label>
          <label>Home<select value={search.type} onChange={set('type')}>
            <option value="">Any kind of home</option>
            {meta.data?.types.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
          </select></label>
          <label>Move in<input type="date" value={search.moveIn} onChange={set('moveIn')} /></label>
          <label>Budget<input type="number" min="0" placeholder="Max £ a week" value={search.max} onChange={set('max')} /></label>
          <button className="btn">Search homes</button>
        </form>

        <section className="section">
          <div className="section-head">
            <div><div className="eyebrow">Neighbourhoods</div><h2>Pick the streets before the sofa.</h2></div>
            <Link to="/explore" className="btn ghost">See them on the map</Link>
          </div>
          <div className="mosaic">
            {boroughs.map((b) => (
              <Link key={b.name} to={'/explore?borough=' + encodeURIComponent(b.name)} className="tile">
                <Photo fallback={areaPhoto(b.name)} alt={b.name} />
                <span className="tile-text"><strong>{b.name}</strong>
                  <small>{b.homes.length ? `${b.homes.length} home${b.homes.length > 1 ? 's' : ''}${cheapest(b.homes) != null ? ` · from ${money(cheapest(b.homes))} a week` : ''}` : 'Explore the area'}</small></span>
              </Link>
            ))}
          </div>
        </section>
      </div>

      <section className="band yellow">
        <div className="wrap band-grid">
          <h2>Find your room before the city gets busy.</h2>
          <div>
            <p>{homes.data ? `${all.length} kinds of home with rooms free today${from != null ? `, from ${money(from)} a week` : ''}.` : 'Rooms, studios and shared flats for students.'}</p>
            <Link to="/explore" className="btn dark">Browse homes</Link>
          </div>
        </div>
      </section>

      <div className="wrap">
        <section className="section">
          <div className="section-head">
            <div><div className="eyebrow">Open doors</div><h2>Good mornings start with the right address.</h2></div>
          </div>
          {homes.loading && <Loading />}
          {homes.error && <Problem text={homes.error} />}
          {homes.data && <div className="grid">{featured.map((h) => <HomeCard key={h.id} home={h} />)}</div>}
          {homes.data && all.length === 0 && <p className="muted">No rooms are open just now. Check back soon.</p>}
        </section>

        <section className="section">
          <div className="section-head">
            <div><div className="eyebrow">Student life</div><h2>London, one practical page at a time.</h2></div>
            <Link to="/guides" className="btn ghost">All guides</Link>
          </div>
          <div className="guide-grid">{GUIDES.map((g) => <GuideCard key={g.slug} guide={g} />)}</div>
        </section>
      </div>

      <section className="band cobalt">
        <div className="wrap">
          <h2>A little closer to the life you’ve imagined.</h2>
          <div className="steps">
            {STEPS.map(([title, text], i) => (
              <div key={title}><span className="num">{i + 1}</span><h3>{title}</h3><p>{text}</p></div>
            ))}
          </div>
          <Link to="/register" className="btn yellow-btn">Create your student account</Link>
        </div>
      </section>
    </>
  );
}
