import { useState } from 'react';
import { navigate, useFetch } from '../lib';
import { areaPhoto, HomeCard, Link, Loading, Photo, Problem } from '../ui';

const STEPS = [
  ['Wander', 'Browse by neighbourhood, budget and campus. Keep the ones that make you pause.'],
  ['Step inside', 'Choose a viewing time from the slots our team has actually opened.'],
  ['Unpack', 'Apply, accept your room, sign your agreement and follow every payment in one place.'],
];

export default function Home() {
  const meta = useFetch('meta/');
  const homes = useFetch('homes/');
  const [search, setSearch] = useState({ borough: '', type: '', max: '' });
  const set = (key) => (e) => setSearch({ ...search, [key]: e.target.value });
  const submit = (e) => {
    e.preventDefault();
    navigate('/explore?' + new URLSearchParams(Object.entries(search).filter(([, v]) => v)));
  };
  return (
    <div className="wrap">
      <section className="hero">
        <Photo fallback="hero" alt="London" />
        <div className="word" aria-hidden="true">London</div>
        <svg className="river" viewBox="0 0 1200 120" fill="none" aria-hidden="true">
          <path d="M0 70 C180 10 330 120 520 70 S820 0 960 60 1120 90 1200 40" stroke="#fffdf9" strokeWidth="3" />
        </svg>
        <div className="body">
          <h1>Your next chapter starts somewhere in London.</h1>
          <p>Rooms and studios for students, in neighbourhoods worth getting lost in.</p>
          <form className="searchbar" onSubmit={submit}>
            <select aria-label="Neighbourhood" value={search.borough} onChange={set('borough')}>
              <option value="">Any neighbourhood</option>
              {meta.data?.boroughs.map((b) => <option key={b}>{b}</option>)}
            </select>
            <select aria-label="Type of home" value={search.type} onChange={set('type')}>
              <option value="">Any kind of home</option>
              {meta.data?.types.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
            </select>
            <input aria-label="Weekly budget" type="number" min="0" placeholder="Max £ a week" value={search.max} onChange={set('max')} />
            <button className="btn">Find your corner</button>
          </form>
        </div>
      </section>

      <section className="section">
        <div className="eyebrow">Open doors</div>
        <h2>Good mornings start with the right address.</h2>
        {homes.loading && <Loading />}
        {homes.error && <Problem text={homes.error} />}
        {homes.data && <div className="grid">{homes.data.homes.slice(0, 3).map((h) => <HomeCard key={h.id} home={h} />)}</div>}
        {homes.data?.homes.length === 0 && <p className="muted">No rooms are open just now. Check back soon.</p>}
        <p style={{ marginTop: 24 }}><Link to="/explore" className="btn ghost">See every home on the map</Link></p>
      </section>

      <section className="section">
        <div className="eyebrow">Neighbourhoods</div>
        <h2>Pick the streets before the sofa.</h2>
        <div className="areas">
          {meta.data?.boroughs.slice(0, 5).map((b) => (
            <Link key={b} to={'/explore?borough=' + encodeURIComponent(b)} className="area">
              <Photo fallback={areaPhoto(b)} alt={b} /><span>{b}</span>
            </Link>
          ))}
        </div>
      </section>

      <section className="section">
        <div className="eyebrow">How it goes</div>
        <h2>A little closer to the life you’ve imagined.</h2>
        <div className="steps">
          {STEPS.map(([title, text], i) => (
            <div className="panel" key={title}><span className="num">{i + 1}</span><h3>{title}</h3><p className="muted">{text}</p></div>
          ))}
        </div>
      </section>
    </div>
  );
}
