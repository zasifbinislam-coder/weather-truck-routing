export const LEVELS = ['Low', 'Moderate', 'High', 'Severe', 'No Travel'];
export const LEVEL_COLORS = ['#2e9e5b', '#e3b505', '#ef7d14', '#d62f2f', '#6d1b7b'];
export const ROUTE_COLORS = { A: '#1d4ed8', B: '#0f766e', C: '#7c3aed' };

// A heatmap frame is [level, wind mph, rain in/hr, snow in/hr].
// `bounds` are the lower edges of Moderate..No Travel, used to colour single conditions.
export const METRICS = {
  risk: { label: 'Risk', value: (frame) => frame[0] },
  wind: { label: 'Wind', unit: 'mph', value: (frame) => frame[1], bounds: [25, 35, 45, 55] },
  rain: { label: 'Rain', unit: 'in/hr', value: (frame) => frame[2], bounds: [0.1, 0.25, 0.5, 1.01] },
  snow: { label: 'Snow', unit: 'in/hr', value: (frame) => frame[3], bounds: [0.5, 1, 2, 3.01] },
};

export function metricColor(metric, frame) {
  const { bounds, value } = METRICS[metric];
  if (!bounds) return LEVEL_COLORS[value(frame)];
  return LEVEL_COLORS[bounds.filter((edge) => value(frame) >= edge).length];
}

export const formatTime = (iso) =>
  new Date(iso).toLocaleString(undefined, {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    timeZoneName: 'short',
  });

export function formatDuration(hours) {
  const minutes = Math.round(hours * 60);
  return `${Math.floor(minutes / 60)}h ${String(minutes % 60).padStart(2, '0')}m`;
}
