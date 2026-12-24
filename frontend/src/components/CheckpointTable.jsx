import { memo } from 'react';
import { formatTime, LEVEL_COLORS, LEVELS } from '../risk.js';

function CheckpointTable({ route, onPick }) {
  return (
    <section className="block">
      <h2>Route {route.id}, point by point</h2>
      <table className="points">
        <thead>
          <tr><th>Mile</th><th>ETA</th><th>Wind</th><th>Rain</th><th>Snow</th><th>Risk</th></tr>
        </thead>
        <tbody>
          {route.checkpoints.map((c) => (
            <tr key={c.mile} tabIndex={0} onClick={() => onPick(c)}
                onKeyDown={(e) => e.key === 'Enter' && onPick(c)}>
              <td>{Math.round(c.mile)}</td>
              <td>{formatTime(c.eta)}</td>
              <td>{Math.round(c.wind_mph)}</td>
              <td>{c.rain_iph.toFixed(2)}</td>
              <td>{c.snow_iph.toFixed(1)}</td>
              <td><span className="badge" style={{ background: LEVEL_COLORS[c.level] }}>{LEVELS[c.level]}</span></td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

export default memo(CheckpointTable);
