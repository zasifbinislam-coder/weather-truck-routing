import L from 'leaflet';
import { useEffect, useRef } from 'react';
import { formatTime, LEVEL_COLORS, LEVELS, ROUTE_COLORS } from '../risk.js';
import { HeatLayer } from './heatLayer.js';

function popup(route, c) {
  const reasons = c.reasons.length ? ` (${c.reasons.join(', ')})` : '';
  return `<strong>Route ${route.id} · mile ${Math.round(c.mile)}</strong><br>ETA ${formatTime(c.eta)}<br>
    <b style="color:${LEVEL_COLORS[c.level]}">${LEVELS[c.level]}</b>${reasons}<br>
    Wind ${Math.round(c.wind_mph)} mph, gusts ${Math.round(c.gust_mph)}<br>
    Rain ${c.rain_iph.toFixed(2)} in/hr · Snow ${c.snow_iph.toFixed(1)} in/hr<br>
    ${c.temp_f == null ? '' : `${Math.round(c.temp_f)} °F`}`;
}

export default function MapView({ plan, selectedId, onSelect, focus, hour, metric, showHeat }) {
  const element = useRef(null);
  const refs = useRef(null);

  useEffect(() => {
    const map = L.map(element.current, { preferCanvas: true }).setView([39.5, -98.35], 4);
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '© OpenStreetMap contributors · Weather: Open-Meteo · Routing: Valhalla',
    }).addTo(map);
    map.createPane('heat').style.zIndex = 350; // above tiles, below routes
    refs.current = { map, routes: L.layerGroup().addTo(map), heat: new HeatLayer() };
    const resize = new ResizeObserver(() => map.invalidateSize());
    resize.observe(element.current);
    return () => {
      resize.disconnect();
      map.remove();
    };
  }, []);

  // Fit the view once per plan, not on every selection change.
  useEffect(() => {
    if (!plan) return;
    const bounds = L.latLngBounds(plan.routes.flatMap((r) => r.geometry));
    refs.current.map.fitBounds(bounds, { padding: [30, 30] });
  }, [plan]);

  useEffect(() => {
    const { routes } = refs.current;
    routes.clearLayers();
    if (!plan) return;
    // The selected route is drawn last so it sits on top.
    const ordered = [...plan.routes].sort((a, b) => (a.id === selectedId) - (b.id === selectedId));
    for (const route of ordered) {
      const selected = route.id === selectedId;
      L.polyline(route.geometry, {
        color: ROUTE_COLORS[route.id], weight: selected ? 6 : 4, opacity: selected ? 0.95 : 0.55,
      })
        .bindTooltip(`Route ${route.id}`, { sticky: true })
        .on('click', () => onSelect(route.id))
        .addTo(routes);
      for (const c of route.checkpoints) {
        L.circleMarker([c.lat, c.lon], {
          radius: selected ? 6 : 3.5, color: '#fff', weight: selected ? 1.5 : 1,
          fillColor: LEVEL_COLORS[c.level], fillOpacity: 1,
        })
          .bindPopup(() => popup(route, c))
          .addTo(routes);
      }
    }
    for (const [place, label] of [[plan.origin, 'Origin'], [plan.destination, 'Destination']]) {
      L.circleMarker([place.lat, place.lon], { radius: 8, color: '#111', weight: 3, fillColor: '#fff', fillOpacity: 1 })
        .bindTooltip(`${label}: ${place.label}`)
        .addTo(routes);
    }
  }, [plan, selectedId, onSelect]);

  useEffect(() => {
    const { map, heat } = refs.current;
    heat.update(plan?.heatmap ?? null, hour, metric);
    if (plan && showHeat) heat.addTo(map);
    else heat.remove();
  }, [plan, hour, metric, showHeat]);

  useEffect(() => {
    if (!focus) return;
    const route = plan?.routes.find((r) => r.id === selectedId);
    if (!route) return;
    L.popup().setLatLng([focus.lat, focus.lon]).setContent(popup(route, focus)).openOn(refs.current.map);
    refs.current.map.panTo([focus.lat, focus.lon]);
  }, [focus]); // eslint-disable-line react-hooks/exhaustive-deps

  return <div className="map" ref={element} />;
}
