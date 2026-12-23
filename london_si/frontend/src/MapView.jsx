// Leaflet is loaded by templates/spa.html; homes of one residence share a marker
import { useEffect, useRef } from 'react';
import { money } from './lib';

export default function MapView({ homes, active, onSelect, small }) {
  const box = useRef(null);
  const map = useRef(null);
  const layer = useRef(null);
  const fitted = useRef('');

  useEffect(() => {
    if (!window.L) return undefined;
    map.current = window.L.map(box.current, { scrollWheelZoom: false }).setView([51.51, -0.09], 12);
    window.L.tileLayer(
  'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
  {
    attribution: '&copy; OpenStreetMap contributors',
    maxZoom: 19
  }
).addTo(map.current);
    layer.current = window.L.layerGroup().addTo(map.current);
    const watcher = new ResizeObserver(() => map.current?.invalidateSize());
    watcher.observe(box.current);
    return () => { watcher.disconnect(); map.current.remove(); map.current = null; };
  }, []);

  useEffect(() => {
    if (!map.current) return;
    layer.current.clearLayers();
    const places = {};
    homes.filter((h) => h.location).forEach((h) => (places[h.residenceId] ||= []).push(h));
    Object.values(places).forEach((list) => {
      const cheapest = Math.min(...list.map((h) => h.weekly ?? Infinity));
      const on = list.some((h) => h.id === active);
      const label = (list.length > 1 ? 'from ' : '') + money(Number.isFinite(cheapest) ? cheapest : null);
      const icon = window.L.divIcon({ className: '', iconSize: null, html: `<span class="pin${on ? ' on' : ''}">${label}</span>` });
      window.L.marker(list[0].location, { icon, title: list[0].name, zIndexOffset: on ? 1000 : 0 })
        .on('click', () => onSelect?.(list[0].id)).addTo(layer.current);
    });
    const points = Object.values(places).map((l) => l[0].location);
    const key = JSON.stringify(points);
    if (points.length && key !== fitted.current) {
      fitted.current = key;
      map.current.fitBounds(points, { padding: [60, 60], maxZoom: 14 });
    }
  }, [homes, active, onSelect]);

  if (!window.L) return <div className={'map' + (small ? ' small-map' : '')}><p style={{ padding: 20 }}>The map needs an Internet connection.</p></div>;
  return <div ref={box} className={'map' + (small ? ' small-map' : '')} />;
}
