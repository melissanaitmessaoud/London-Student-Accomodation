// Google map with one price marker per residence, kept in step with the cards
import { useEffect, useRef, useState } from 'react';
import { money, useFetch } from './lib';
import { createPin, loadMaps } from './gmaps';
import { Link } from './ui';

const CENTRE = { lat: 51.51, lng: -0.09 };
const toLatLng = ([lat, lng]) => ({ lat: Number(lat), lng: Number(lng) });

export default function MapView({ homes, active, onSelect, onHover, onBounds, small }) {
  const meta = useFetch('meta/');
  const box = useRef(null);
  const [map, setMap] = useState(null);
  const [problem, setProblem] = useState('');
  const [picked, setPicked] = useState(null); // residence id shown in the preview card
  const pins = useRef(new Map());
  const fitted = useRef('');
  const handlers = useRef({});
  handlers.current = { onSelect, onHover, onBounds };
  const key = meta.data?.mapsKey;

  useEffect(() => {
    if (!key) return undefined;
    let alive = true;
    const rejected = () => setProblem('Google rejected the Maps key. Check that the Maps JavaScript API and billing are enabled, and that this address is allowed.');
    window.addEventListener('maps-auth-failure', rejected);
    loadMaps(key).then((maps) => {
      if (!alive || !box.current) return;
      const created = new maps.Map(box.current, {
        center: CENTRE, zoom: 12, mapTypeControl: false, streetViewControl: false,
        fullscreenControl: !small, gestureHandling: 'cooperative', clickableIcons: false,
      });
      created.addListener('idle', () => {
        const bounds = created.getBounds();
        if (bounds) handlers.current.onBounds?.(bounds.toJSON());
      });
      created.addListener('click', () => setPicked(null));
      setMap(created);
    }).catch((e) => alive && setProblem(e.message));
    return () => {
      alive = false;
      window.removeEventListener('maps-auth-failure', rejected);
      pins.current.forEach((pin) => pin.setMap(null));
      pins.current.clear();
    };
  }, [key, small]);

  const places = {};
  homes.filter((h) => h.location).forEach((h) => (places[h.residenceId] ||= []).push(h));
  const signature = Object.keys(places).sort().join();

  useEffect(() => {
    if (!map) return;
    const maps = window.google.maps;
    pins.current.forEach((pin, id) => {
      if (!places[id]) { pin.setMap(null); pins.current.delete(id); }
    });
    Object.entries(places).forEach(([id, list]) => {
      let pin = pins.current.get(id);
      if (!pin) {
        pin = createPin(maps, toLatLng(list[0].location),
          () => { setPicked(id); handlers.current.onSelect?.(pin.homeId); },
          () => handlers.current.onHover?.(pin.homeId));
        pin.setMap(map);
        pins.current.set(id, pin);
      }
      const prices = list.map((h) => h.weekly).filter((n) => n != null);
      const on = list.some((h) => h.id === active);
      pin.homeId = list[0].id;
      pin.el.textContent = (list.length > 1 ? 'from ' : '') + money(prices.length ? Math.min(...prices) : null);
      pin.el.setAttribute('aria-label', `${list[0].name}, ${pin.el.textContent} a week`);
      pin.el.classList.toggle('on', on);
    });
    // re-frame only when the set of residences changes, never on hover
    if (signature && signature !== fitted.current && !handlers.current.onBounds?.locked) {
      fitted.current = signature;
      const bounds = new maps.LatLngBounds();
      Object.values(places).forEach((list) => bounds.extend(toLatLng(list[0].location)));
      if (Object.keys(places).length === 1) { map.setCenter(bounds.getCenter()); map.setZoom(15); }
      else map.fitBounds(bounds, 70);
    }
  }, [map, homes, active]);

  const message = problem
    || (meta.error && meta.error)
    || (meta.data && !key && 'Map not configured. Add GOOGLE_MAPS_API_KEY to london_si/.env and restart the server.');
  const preview = picked && places[picked];

  return (
    <div className={'map' + (small ? ' small-map' : '')}>
      <div ref={box} className="map-canvas" />
      {message && <div className="map-message" role="alert"><p>{message}</p></div>}
      {!small && preview && (
        <div className="map-preview">
          <button type="button" className="map-close" aria-label="Close preview" onClick={() => setPicked(null)}>✕</button>
          <div className="eyebrow">{preview[0].borough}</div>
          <strong>{preview[0].name}</strong>
          {preview.map((h) => (
            <Link key={h.id} to={`/home/${h.residenceId}/${h.typeId}`}>
              <span>{h.typeLabel}</span><span>{money(h.weekly)} a week →</span>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
