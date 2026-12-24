import { useCallback, useEffect, useMemo, useState } from 'react';
import { money, useFetch } from '../lib';
import { HomeCard, Loading, Problem } from '../ui';
import MapView from '../MapView';
import SortMenu from '../SortMenu';

const EMPTY = { q: '', borough: '', type: '', max: '', unit: 'weekly', moveIn: '', weeks: '44', university: '', km: '', bathroom: false, furnished: false, amenities: [] };
const SORTS = { low: 'Price: low to high', high: 'Price: high to low', near: 'Closest to campus', name: 'Name' };

// filters <-> address bar, so a search can be shared and survives "back"
function fromQuery(query) {
  const values = { ...EMPTY, ...Object.fromEntries(query) };
  values.bathroom = query.get('bathroom') === '1';
  values.furnished = query.get('furnished') === '1';
  values.amenities = query.get('amenities')?.split(',').filter(Boolean) || [];
  delete values.sort;
  return values;
}
function toQuery(filters, sort) {
  const out = new URLSearchParams();
  Object.entries(filters).forEach(([key, value]) => {
    const text = Array.isArray(value) ? value.join(',') : value === true ? '1' : value || '';
    if (text && text !== String(EMPTY[key])) out.set(key, text);
  });
  if (sort !== 'low') out.set('sort', sort);
  return out.toString();
}
const inside = (bounds, [lat, lng]) => lat <= bounds.north && lat >= bounds.south
  && (bounds.west <= bounds.east ? lng >= bounds.west && lng <= bounds.east : lng >= bounds.west || lng <= bounds.east);

export default function Explore({ query }) {
  const [filters, setFilters] = useState(() => fromQuery(query));
  const [sort, setSort] = useState(() => (SORTS[query.get('sort')] ? query.get('sort') : 'low'));
  const [panel, setPanel] = useState(false);
  const [view, setView] = useState('list');
  const [shown, setShown] = useState(8);
  const [active, setActive] = useState(null);
  const [follow, setFollow] = useState(false);
  const [bounds, setBounds] = useState(null);
  const meta = useFetch('meta/');
  // availability and distance are computed by Django; the rest is filtered here
  const server = new URLSearchParams(Object.entries({ moveIn: filters.moveIn, weeks: filters.weeks, university: filters.university }).filter(([, v]) => v));
  const result = useFetch('homes/?' + server);
  const all = result.data?.homes || [];
  const set = (key, value) => { setFilters((f) => ({ ...f, [key]: value })); setShown(8); };
  const input = (key) => ({ value: filters[key], onChange: (e) => set(key, e.target.value) });
  const reset = () => { setFilters(EMPTY); setShown(8); setFollow(false); };

  useEffect(() => {
    const search = toQuery(filters, sort);
    window.history.replaceState({}, '', '/app/explore' + (search ? '?' + search : ''));
  }, [filters, sort]);

  const homes = useMemo(() => {
    const words = filters.q.toLowerCase().split(/\s+/).filter(Boolean);
    const list = all.filter((h) => {
      const text = [h.name, h.borough, h.postcode, h.address, h.typeLabel].join(' ').toLowerCase();
      return words.every((w) => text.includes(w))
        && (!filters.borough || h.borough === filters.borough)
        && (!filters.type || h.type === filters.type)
        && (!filters.max || (h[filters.unit] != null && h[filters.unit] <= Number(filters.max)))
        && (!filters.km || !filters.university || (h.distanceKm != null && h.distanceKm <= Number(filters.km)))
        && (!filters.bathroom || h.privateBathroom)
        && (!filters.furnished || h.furnished)
        && filters.amenities.every((a) => h.amenities.includes(a));
    });
    const price = (h) => h.weekly ?? Infinity;
    return list.sort({
      low: (a, b) => price(a) - price(b),
      high: (a, b) => (b.weekly ?? 0) - (a.weekly ?? 0),
      near: (a, b) => (a.distanceKm ?? Infinity) - (b.distanceKm ?? Infinity),
      name: (a, b) => a.name.localeCompare(b.name),
    }[sort]);
  }, [result.data, filters, sort]);

  const visible = follow && bounds ? homes.filter((h) => h.location && inside(bounds, h.location)) : homes;

  const amenities = [...new Set(all.flatMap((h) => h.amenities))].sort();
  const chips = [
    filters.q && ['q', `“${filters.q}”`],
    filters.borough && ['borough', filters.borough],
    filters.type && ['type', meta.data?.types.find((t) => t.value === filters.type)?.label],
    filters.max && ['max', `up to ${money(filters.max)} ${filters.unit}`],
    filters.moveIn && ['moveIn', `from ${filters.moveIn}`],
    filters.university && ['university', meta.data?.universities.find((u) => u.id === filters.university)?.name],
    filters.km && ['km', `within ${filters.km} km`],
    filters.bathroom && ['bathroom', 'Private bathroom'],
    filters.furnished && ['furnished', 'Furnished'],
    filters.amenities.length > 0 && ['amenities', filters.amenities.join(', ')],
  ].filter(Boolean);

  const select = useCallback((id) => {
    setActive(id);
    setShown(999);
    setTimeout(() => document.getElementById('card-' + id)?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }), 60);
  }, []);
  // while the list follows the map, filtering must not move the map under the user
  const onBounds = useCallback((b) => setBounds(b), []);
  onBounds.locked = follow;

  return (
    <>
      <div className="wrap wide explore-head">
        <h1 className="explore-title">Find your corner of London.</h1>
        <div className="toolbar">
          <input className="search-input" type="search" list="places" placeholder="Search area, residence or postcode" aria-label="Search" {...input('q')} />
          <datalist id="places">{[...new Set(all.flatMap((h) => [h.borough, h.name, h.postcode]))].map((p) => <option key={p} value={p} />)}</datalist>
          <select aria-label="Neighbourhood" {...input('borough')}><option value="">All neighbourhoods</option>{meta.data?.boroughs.map((b) => <option key={b}>{b}</option>)}</select>
          <button className={'chip filters-toggle' + (panel ? ' on' : '')} aria-expanded={panel} onClick={() => setPanel(!panel)}>Filters{chips.length ? ` (${chips.length})` : ''}</button>
          <SortMenu options={SORTS} value={sort} onChange={setSort} />
        </div>
        <div className="chips type-row">
          <button className={'chip' + (!filters.type ? ' on' : '')} onClick={() => set('type', '')}>All homes</button>
          {meta.data?.types.map((t) => (
            <button key={t.value} className={'chip' + (filters.type === t.value ? ' on' : '')} onClick={() => set('type', filters.type === t.value ? '' : t.value)}>{t.label}</button>
          ))}
        </div>
        {panel && (
          <div className="panel filters">
            <label className="field">Budget per<select {...input('unit')}><option value="weekly">week</option><option value="monthly">month</option></select></label>
            <label className="field">{filters.max ? `Up to ${money(filters.max)}` : 'Any price'}
              <input type="range" min="100" max={filters.unit === 'weekly' ? 600 : 2600} step="10" value={filters.max || (filters.unit === 'weekly' ? 600 : 2600)} onChange={(e) => set('max', e.target.value)} /></label>
            <label className="field">Move in<input type="date" {...input('moveIn')} /></label>
            <label className="field">Weeks of stay<input type="number" min="1" max="104" {...input('weeks')} /></label>
            <label className="field">Near university<select {...input('university')}><option value="">No preference</option>{meta.data?.universities.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</select></label>
            <label className="field">Max distance (km)<input type="number" min="1" disabled={!filters.university} {...input('km')} /></label>
            <div>
              <label className="check"><input type="checkbox" checked={filters.bathroom} onChange={(e) => set('bathroom', e.target.checked)} />Private bathroom</label>
              <label className="check"><input type="checkbox" checked={filters.furnished} onChange={(e) => set('furnished', e.target.checked)} />Furnished</label>
            </div>
            <div className="chips full">
              {amenities.map((a) => (
                <button key={a} className={'chip' + (filters.amenities.includes(a) ? ' on' : '')}
                  onClick={() => set('amenities', filters.amenities.includes(a) ? filters.amenities.filter((x) => x !== a) : [...filters.amenities, a])}>{a}</button>
              ))}
            </div>
          </div>
        )}
        <div className="chips result-line">
          <strong aria-live="polite">{visible.length} home{visible.length === 1 ? '' : 's'}{follow ? ' in this map area' : ''}</strong>
          {chips.map(([key, label]) => <button key={key} className="chip on" onClick={() => set(key, EMPTY[key])}>{label} ✕</button>)}
          {chips.length > 0 && <button className="chip" onClick={reset}>Clear all</button>}
        </div>
      </div>

      <div className={'split show-' + view}>
        <div className="results-col">
          {result.error && <Problem text={result.error} />}
          {result.loading && !result.data ? <Loading /> : (
            <div className="results">{visible.slice(0, shown).map((h) => <HomeCard key={h.id} home={h} active={h.id === active} onHover={setActive} />)}</div>
          )}
          {!result.loading && !result.error && visible.length === 0 && (
            <div className="panel"><h3>Nothing on this street yet.</h3><p className="muted">Loosen a filter, move the map or try another move-in date.</p>
              <button className="btn" onClick={reset}>Start again</button></div>
          )}
          {visible.length > shown && <p><button className="btn ghost" onClick={() => setShown(shown + 8)}>Show more homes</button></p>}
        </div>
        <div className="map-col">
          <div className="map-stick">
            <label className="follow"><input type="checkbox" checked={follow} onChange={(e) => setFollow(e.target.checked)} />Search as I move the map</label>
            <MapView homes={homes} active={active} onSelect={select} onHover={setActive} onBounds={onBounds} />
          </div>
        </div>
      </div>
      <button className="btn view-switch" onClick={() => setView(view === 'list' ? 'map' : 'list')}>{view === 'list' ? 'Show map' : 'Show list'}</button>
    </>
  );
}
