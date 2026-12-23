import { money, useFetch } from '../lib';
import { areaPhoto, Link, Loading, Photo, Problem } from '../ui';
import MapView from '../MapView';

export default function Listing({ residence, type }) {
  const { data, error, loading } = useFetch(`homes/${residence}/${type}/`);
  if (loading) return <div className="wrap section"><Loading /></div>;
  if (error) return <div className="wrap section"><Problem text={error} /><Link to="/explore" className="btn">Back to the homes</Link></div>;
  const h = data.home;
  const facts = [[h.typeLabel, 'Type'], [h.capacity, h.capacity > 1 ? 'Residents' : 'Resident'],
    [h.surface ? `${h.surface} m²` : '—', 'From'], [h.privateBathroom ? 'Private' : 'Shared', 'Bathroom']];
  return (
    <div className="wrap" style={{ paddingTop: 20 }}>
      <div className="gallery">
        <Photo src={h.photos[0]} fallback={`type-${h.type}`} alt={`Room at ${h.name}`} illustrative />
        <Photo src={h.photos[1]} fallback={areaPhoto(h.borough)} alt={h.borough} />
        <Photo src={h.photos[2]} fallback="shared-space" alt="Shared space" illustrative />
      </div>
      <div className="columns section" style={{ paddingTop: 36 }}>
        <div>
          <div className="eyebrow">{h.borough} · {h.postcode}</div>
          <h1>{h.name}</h1>
          <p className="muted">{h.address}, London</p>
          <div className="facts">{facts.map(([value, label]) => <div key={label}><b>{value}</b><span className="muted small">{label}</span></div>)}</div>

          <h2>Life around the corner</h2>
          <p>{h.description || 'Our team is still writing this neighbourhood’s story.'}</p>

          <h2 style={{ marginTop: 40 }}>Inside your door</h2>
          <div className="tags">{h.amenities.map((a) => <span key={a}>{a}</span>)}</div>
          <p>{h.furnished ? `Furnished: ${h.furniture}.` : 'Unfurnished, ready for your own things.'} {h.accessibility}</p>
          {data.facilities.length > 0 && <ul className="list">{data.facilities.map((f) => <li key={f.name}><span>{f.name}</span><span className="muted">{f.category}</span></li>)}</ul>}

          <h2 style={{ marginTop: 40 }}>Finding your way</h2>
          {h.location ? <MapView homes={[h]} active={h.id} small /> : <p className="muted">This address is not on the map yet.</p>}
          {data.universities.length > 0 && <ul className="list">{data.universities.map((u) => <li key={u.name}><span>{u.name}</span><span className="muted">{u.km} km, straight line</span></li>)}</ul>}

          <h2 style={{ marginTop: 40 }}>Before you move in</h2>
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
          <p>{h.freeRooms} room{h.freeRooms > 1 ? 's' : ''} free for a 44-week stay from today.</p>
          <Link to={`/viewing/${residence}/${type}`} className="btn" style={{ width: '100%' }}>Book a viewing</Link>
          <Link to={`/apply/${residence}/${type}`} className="btn ghost" style={{ width: '100%', marginTop: 10 }}>Apply for this home</Link>
          <p className="muted small" style={{ marginTop: 16 }}>{[data.phone, data.email].filter(Boolean).join(' · ')}</p>
        </aside>
      </div>
    </div>
  );
}
