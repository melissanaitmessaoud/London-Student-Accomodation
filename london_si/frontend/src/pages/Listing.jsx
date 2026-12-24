import { useEffect, useMemo, useState } from 'react';
import { money, navigate, useFetch } from '../lib';
import { areaPhoto, Link, Loading, Photo, Problem } from '../ui';
import Calendar, { dayKey } from '../Calendar';
import MapView from '../MapView';

const addWeeks = (date, weeks) => {
  const d = new Date(date + 'T12:00:00Z');
  d.setUTCDate(d.getUTCDate() + weeks * 7);
  return d.toISOString().slice(0, 10);
};

function Gallery({ home }) {
  const [at, setAt] = useState(null);
  // uploaded photos first; illustrative ones fill the empty places
  const shots = [...home.photos.map((src) => ({ src, alt: `Photo of ${home.name}` })),
    ...[[`type-${home.type}`, `${home.typeLabel} at ${home.name}`], [areaPhoto(home.borough), home.borough], ['shared-space', 'Shared space']]
      .slice(Math.min(home.photos.length, 3)).map(([fallback, alt]) => ({ fallback, alt }))];
  const move = (n) => setAt((i) => (i + n + shots.length) % shots.length);
  useEffect(() => {
    if (at === null) return undefined;
    const keys = (e) => { if (e.key === 'Escape') setAt(null); if (e.key === 'ArrowRight') move(1); if (e.key === 'ArrowLeft') move(-1); };
    window.addEventListener('keydown', keys);
    document.body.style.overflow = 'hidden';
    return () => { window.removeEventListener('keydown', keys); document.body.style.overflow = ''; };
  }, [at === null]);
  return (
    <>
      <div className="gallery">
        {shots.slice(0, 3).map((s, i) => (
          <button type="button" key={i} onClick={() => setAt(i)} aria-label={`Open photo ${i + 1}: ${s.alt}`}>
            <Photo {...s} illustrative eager />
          </button>
        ))}
      </div>
      {at !== null && (
        <div className="lightbox" role="dialog" aria-modal="true" aria-label="Photos" onClick={() => setAt(null)}>
          <div onClick={(e) => e.stopPropagation()}>
            <Photo key={at} {...shots[at]} illustrative eager />
            <div className="lightbox-bar">
              <button type="button" className="btn ghost" onClick={() => move(-1)}>‹ Previous</button>
              <span>{at + 1} / {shots.length}</span>
              <button type="button" className="btn ghost" onClick={() => move(1)}>Next ›</button>
              <button type="button" className="btn" autoFocus onClick={() => setAt(null)}>Close</button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}

// asks Django whether a room is free for the chosen stay (same rules as booking)
function Stay({ residence, type, moveIn, weeks, setMoveIn, setWeeks }) {
  const path = moveIn && `homes/${residence}/${type}/?` + new URLSearchParams({ moveIn, weeks });
  const check = useFetch(path);
  const departure = moveIn && addWeeks(moveIn, weeks);
  const free = check.data?.home.freeRooms;
  return (
    <div className="stay">
      <div className="stay-fields">
        <label className="field">Move in<input type="date" value={moveIn} onChange={(e) => setMoveIn(e.target.value)} /></label>
        <label className="field">Stay<select value={weeks} onChange={(e) => setWeeks(Number(e.target.value))}>
          {[12, 26, 40, 44, 51].map((w) => <option key={w} value={w}>{w} weeks</option>)}</select></label>
      </div>
      <div aria-live="polite">
        {moveIn && check.loading && <p className="muted small">Checking rooms…</p>}
        {moveIn && !check.loading && check.error && <div className="notice bad">{check.error}</div>}
        {moveIn && !check.loading && !check.error && free > 0 && <div className="notice">{free} room{free > 1 ? 's' : ''} free until {departure}.</div>}
      </div>
      <button type="button" className="btn ghost" disabled={!moveIn || check.loading || !!check.error}
        onClick={() => navigate(`/apply/${residence}/${type}?` + new URLSearchParams({ arrival: moveIn, departure }))}>Apply for these dates</button>
    </div>
  );
}

function Viewings({ residence, type }) {
  const slots = useFetch(`residences/${residence}/slots/`);
  const open = useMemo(() => {
    const days = {};
    slots.data?.slots.filter((s) => s.free > 0).forEach((s) => (days[dayKey(s.startsAt)] ||= []).push(s));
    return days;
  }, [slots.data]);
  if (slots.error) return <Problem text={slots.error} />;
  if (!slots.data) return <p className="muted">Loading viewing times…</p>;
  if (!Object.keys(open).length) return <p className="muted">No viewing times are open for this residence yet.</p>;
  return (
    <div className="panel viewing-cal">
      <Calendar open={open} value="" onChange={(day) => navigate(`/viewing/${residence}/${type}?day=${day}`)} />
    </div>
  );
}

export default function Listing({ residence, type }) {
  const { data, error, loading } = useFetch(`homes/${residence}/${type}/`);
  const [moveIn, setMoveIn] = useState('');
  const [weeks, setWeeks] = useState(44);
  if (loading) return <div className="wrap section"><Loading /></div>;
  if (error) return <div className="wrap section"><Problem text={error} /><Link to="/explore" className="btn">Back to the homes</Link></div>;
  const h = data.home;
  const facts = [[h.typeLabel, 'Type'], [h.capacity, h.capacity > 1 ? 'Residents' : 'Resident'],
    [h.surface ? `${h.surface} m²` : '—', 'From'], [h.privateBathroom ? 'Private' : 'Shared', 'Bathroom']];
  return (
    <div className="wrap" style={{ paddingTop: 20 }}>
      <p className="crumbs small"><Link to="/explore">All homes</Link> / <Link to={'/explore?borough=' + encodeURIComponent(h.borough)}>{h.borough}</Link> / <span>{h.name}</span></p>
      <Gallery home={h} />
      <div className="columns section" style={{ paddingTop: 36 }}>
        <div>
          <div className="eyebrow">{h.borough} · {h.postcode}</div>
          <h1>{h.name}</h1>
          <p className="muted">{h.address}, London</p>
          <div className="facts">{facts.map(([value, label]) => <div key={label}><b>{value}</b><span className="muted small">{label}</span></div>)}</div>

          <h2>Life around the corner</h2>
          <p>{h.description || 'Our team is still writing this neighbourhood’s story.'}</p>

          <h2 className="gap">Inside your door</h2>
          <div className="tags">{h.amenities.map((a) => <span key={a}>{a}</span>)}</div>
          <p>{h.furnished ? `Furnished: ${h.furniture}.` : 'Unfurnished, ready for your own things.'} {h.accessibility}</p>
          {data.facilities.length > 0 && <ul className="list">{data.facilities.map((f) => <li key={f.name}><span>{f.name}</span><span className="muted">{f.category}</span></li>)}</ul>}

          <h2 className="gap">Come and see it</h2>
          <Viewings residence={residence} type={type} />

          <h2 className="gap">Finding your way</h2>
          {h.location ? <MapView homes={[h]} active={h.id} small /> : <p className="muted">This address is not on the map yet.</p>}
          {data.universities.length > 0 && <ul className="list">{data.universities.map((u) => <li key={u.name}><span>{u.name}</span><span className="muted">{u.km} km, straight line</span></li>)}</ul>}

          <h2 className="gap">Before you move in</h2>
          <ul className="list">
            <li><span>Included in the rent</span><span className="muted">{h.includedCharges || 'Ask our team'}</span></li>
            <li><span>Guarantor</span><span className="muted">{h.guarantor}</span></li>
            <li><span>Security deposit</span><span className="muted">Set in your agreement, shown apart from rent</span></li>
            <li><span>Before check-in</span><span className="muted">A Right to Rent check</span></li>
          </ul>
        </div>
        <aside className="panel aside">
          <div><span className="price">{money(h.weekly)}</span> <span className="muted">a week</span></div>
          <p className="muted small">About {money(h.monthly)} a month</p>
          <Stay {...{ residence, type, moveIn, weeks, setMoveIn, setWeeks }} />
          <Link to={`/viewing/${residence}/${type}`} className="btn" style={{ width: '100%', marginTop: 10 }}>Book a viewing</Link>
          <p className="muted small" style={{ marginTop: 16 }}>{[data.phone, data.email].filter(Boolean).join(' · ')}</p>
        </aside>
      </div>
    </div>
  );
}
