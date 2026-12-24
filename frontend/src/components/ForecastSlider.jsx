import { useEffect, useState } from 'react';
import { formatTime, LEVEL_COLORS, LEVELS, METRICS } from '../risk.js';

export default function ForecastSlider({ heatmap, hour, setHour, metric, setMetric, show, setShow }) {
  const [playing, setPlaying] = useState(false);
  const time = new Date(Date.parse(heatmap.start) + hour * 3600_000).toISOString();
  const { bounds, unit } = METRICS[metric];

  useEffect(() => {
    if (!playing) return;
    const timer = setInterval(() => setHour((h) => (h + 1) % (heatmap.hours + 1)), 400);
    return () => clearInterval(timer);
  }, [playing, heatmap, setHour]);

  return (
    <div className="forecast">
      <div className="forecast-row">
        <label className="toggle">
          <input type="checkbox" checked={show} onChange={(e) => setShow(e.target.checked)} /> Heatmap
        </label>
        {Object.entries(METRICS).map(([key, m]) => (
          <button key={key} className={key === metric ? 'chip active' : 'chip'} aria-pressed={key === metric}
                  onClick={() => setMetric(key)}>
            {m.label}
          </button>
        ))}
        <strong>+{hour}h · {formatTime(time)}</strong>
      </div>
      <div className="forecast-row">
        <button className="chip" onClick={() => setPlaying((p) => !p)}>{playing ? 'Pause' : 'Play'}</button>
        <input type="range" min="0" max={heatmap.hours} value={hour} aria-label="Forecast hour after departure"
               onChange={(e) => { setPlaying(false); setHour(Number(e.target.value)); }} />
      </div>
      <div className="legend">
        {LEVELS.map((name, i) => (
          <span key={name}>
            <i style={{ background: LEVEL_COLORS[i] }} />
            {bounds ? (i === 0 ? `<${bounds[0]}` : `≥${bounds[i - 1]}`) : name}
          </span>
        ))}
        {unit && <span>{unit}</span>}
      </div>
    </div>
  );
}
