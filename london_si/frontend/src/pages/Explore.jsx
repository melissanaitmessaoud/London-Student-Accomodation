import { useCallback, useMemo, useState } from 'react';
import { money, useFetch } from '../lib';
import { HomeCard, Loading, Problem } from '../ui';
import MapView from '../MapView';

const EMPTY = { q: '', borough: '', type: '', max: '', unit: 'weekly', moveIn: '', weeks: '44', university: '', km: '', bathroom: false, furnished: false, amenities: [] };
const SORTS = { low: 'Price: low to high', high: 'Price: high to low', near: 'Closest to campus', name: 'Name' };

export default function Explore({ query }) {
  const [filters, setFilters] = useState(() => ({ ...EMPTY, ...Object.fromEntries(query) }));
  const [sort, setSort] = useState('low');
  const [panel, setPanel] = useState(false);
  const [view, setView] = useState('list');
  const [shown, setShown] = useState(8);
  const [active, setActive] = useState(null);
  const meta = useFetch('meta/');
  // availability and distance are computed by Django; the rest is filtered here
  const server = new URLSearchParams(Object.entries({ moveIn: filters.moveIn, weeks: filters.weeks, university: filters.university }).filter(([, v]) => v));
  const result = useFetch('homes/?' + server);
  const all = result.data?.homes || [];
  const set = (key, value) => { setFilters((f) => ({ ...f, [key]: value })); setShown(8); };
  const input = (key) => ({ value: filters[key], onChange: (e) => set(key, e.target.value) });

  const homes = useMemo(() => {
    const text = filters.q.toLowerCase();
    const list = all.filter((h) =>
      (!text || [h.name, h.borough, h.postcode, h.address].join(' ').toLowerCase().includes(text))
      && (!filters.borough || h.borough === filters.borough)
      && (!filters.type || h.type === filters.type)
      && (!filters.max || (h[filters.unit] != null && h[filters.unit] <= Number(filters.max)))
      && (!filters.km || !filters.university || (h.distanceKm != null && h.distanceKm <= Number(filters.km)))
      && (!filters.bathroom || h.privateBathroom)
      && (!filters.furnished || h.furnished)
      && filters.amenities.every((a) => h.amenities.includes(a)));
    const price = (h) => h.weekly ?? Infinity;
    return list.sort({
      low: (a, b) => price(a) - price(b),
      high: (a, b) => (b.weekly ?? 0) - (a.weekly ?? 0),
      near: (a, b) => (a.distanceKm ?? Infinity) - (b.distanceKm ?? Infinity),
      name: (a, b) => a.name.localeCompare(b.name),
    }[sort]);
  }, [result.data, filters, sort]);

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
    setView('list');
    setShown(999);
    setTimeout(() => document.getElementById('card-' + id)?.scrollIntoView({ behavior: 'smooth', block: 'center' }), 60);
  }, []);

  return (
    <>
      <div className="wrap explore-head" style={{ maxWidth: 1400 }}>
        <h2>Find your corner of London.</h2>
        <div className="toolbar">
          <input list="places" placeholder="Area, residence or postcode" aria-label="Search" {...input('q')} />
          <datalist id="places">{[...new Set(all.flatMap((h) => [h.borough, h.name, h.postcode]))].map((p) => <option key={p} value={p} />)}</datalist>
          {meta.data?.types.map((t) => (
            <button key={t.value} className={'chip' + (filters.type === t.value ? ' on' : '')} onClick={() => set('type', filters.type === t.value ? '' : t.value)}>{t.label}</button>
          ))}
          <button className={'chip' + (panel ? ' on' : '')} aria-expanded={panel} onClick={() => setPanel(!panel)}>All filters</button>
          <select aria-label="Sort by" value={sort} onChange={(e) => setSort(e.target.value)}>
            {Object.entries(SORTS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        </div>
        {panel && (
          <div className="panel filters">
            <label className="field">Neighbourhood<select {...input('borough')}><option value="">Anywhere</option>{meta.data?.boroughs.map((b) => <option key={b}>{b}</option>)}</select></label>
            <label className="field">Budget per<select {...input('unit')}><option value="weekly">week</option><option value="monthly">month</option></select></label>
            <label className="field">{filters.max ? `Up to ${money(filters.max)}` : 'Any price'}
              <input type="range" min="100" max={filters.unit === 'weekly' ? 600 : 2600} step="10" value={filters.max || (filters.unit === 'weekly' ? 600 : 2600)} onChange={(e) => set('max', e.target.value)} /></label>
            <label className="field">Move in<input type="date" {...input('moveIn')} /></label>
            <label className="field">Weeks of stay<input type="number" min="1" max="104" {...input('weeks')} /></label>
            <label className="field">Near university<select {...input('university')}><option value="">No preference</option>{meta.data?.universities.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</select></label>
            <label className="field">Max distance (km)<input type="number" min="1" disabled={!filters.university} {...input('km')} /></label>
            <div>
              <label className="check"><input type="checkbox" checked={!!filters.bathroom} onChange={(e) => set('bathroom', e.target.checked)} />Private bathroom</label>
              <label className="check"><input type="checkbox" checked={!!filters.furnished} onChange={(e) => set('furnished', e.target.checked)} />Furnished</label>
            </div>
            <div style={{ gridColumn: '1 / -1' }} className="chips">
              {amenities.map((a) => (
                <button key={a} className={'chip' + (filters.amenities.includes(a) ? ' on' : '')}
                  onClick={() => set('amenities', filters.amenities.includes(a) ? filters.amenities.filter((x) => x !== a) : [...filters.amenities, a])}>{a}</button>
              ))}
            </div>
          </div>
        )}
        <div className="chips" style={{ marginTop: 10, alignItems: 'center' }}>
          <strong aria-live="polite">{homes.length} home{homes.length === 1 ? '' : 's'}</strong>
          {chips.map(([key, label]) => <button key={key} className="chip on" onClick={() => set(key, EMPTY[key])}>{label} ✕</button>)}
          {chips.length > 0 && <button className="chip" onClick={() => { setFilters(EMPTY); setShown(8); }}>Clear all</button>}
        </div>
      </div>

      <div className={'split show-' + view}>
        <div className="map-col"><MapView homes={homes} active={active} onSelect={select} /></div>
        <div className="results-col">
          {result.error && <Problem text={result.error} />}
          {result.loading && !result.data ? <Loading /> : (
            <div className="results">{homes.slice(0, shown).map((h) => <HomeCard key={h.id} home={h} active={h.id === active} onHover={setActive} />)}</div>
          )}
          {!result.loading && !result.error && homes.length === 0 && (
            <div className="panel"><h3>Nothing on this street yet.</h3><p className="muted">Loosen a filter or try another move-in date.</p>
              <button className="btn" onClick={() => setFilters(EMPTY)}>Start again</button></div>
          )}
          {homes.length > shown && <p><button className="btn ghost" onClick={() => setShown(shown + 8)}>Show more homes</button></p>}
        </div>
      </div>
      {!panel && <button className="btn view-switch" onClick={() => setView(view === 'list' ? 'map' : 'list')}>{view === 'list' ? 'Show map' : 'Show list'}</button>}
    </>
  );
}
