import L from 'leaflet';
import { metricColor, METRICS } from '../risk.js';

const METERS_PER_MILE = 1609.34;
const PADDING = 0.2; // draw a margin around the view so panning does not show empty edges

/** A canvas overlay that paints one forecast hour. Worse values are drawn on top, so they are never hidden. */
export const HeatLayer = L.Layer.extend({
  initialize() {
    this._data = null;
    this._hour = 0;
    this._metric = 'risk';
  },

  onAdd(map) {
    this._canvas = L.DomUtil.create('canvas', 'heat-canvas leaflet-zoom-hide');
    map.getPane('heat').appendChild(this._canvas);
    map.on('moveend zoomend resize', this._schedule, this);
    this._schedule();
  },

  onRemove(map) {
    map.off('moveend zoomend resize', this._schedule, this);
    cancelAnimationFrame(this._frame);
    this._canvas.remove();
  },

  update(data, hour, metric) {
    Object.assign(this, { _data: data, _hour: hour, _metric: metric });
    if (this._map) this._schedule();
  },

  _schedule() {
    cancelAnimationFrame(this._frame);
    this._frame = requestAnimationFrame(() => this._draw());
  },

  _draw() {
    const map = this._map;
    const size = map.getSize();
    const margin = size.multiplyBy(PADDING).round();
    const canvas = this._canvas;
    canvas.width = size.x + margin.x * 2;
    canvas.height = size.y + margin.y * 2;
    const topLeft = map.containerPointToLayerPoint([-margin.x, -margin.y]);
    L.DomUtil.setPosition(canvas, topLeft);
    if (!this._data) return;

    const context = canvas.getContext('2d');
    const value = METRICS[this._metric].value;
    const cells = [...this._data.cells].sort((a, b) => value(a.frames[this._hour]) - value(b.frames[this._hour]));
    for (const cell of cells) {
      const center = map.latLngToLayerPoint([cell.lat, cell.lon]).subtract(topLeft);
      const north = L.latLng(cell.lat, cell.lon).toBounds(this._data.radius_miles * METERS_PER_MILE * 2).getNorth();
      const radius = center.y + topLeft.y - map.latLngToLayerPoint([north, cell.lon]).y;
      const color = metricColor(this._metric, cell.frames[this._hour]);
      const gradient = context.createRadialGradient(center.x, center.y, 0, center.x, center.y, radius);
      gradient.addColorStop(0, `${color}ff`);
      gradient.addColorStop(0.55, `${color}cc`);
      gradient.addColorStop(1, `${color}00`);
      context.fillStyle = gradient;
      context.beginPath();
      context.arc(center.x, center.y, radius, 0, Math.PI * 2);
      context.fill();
    }
  },
});
