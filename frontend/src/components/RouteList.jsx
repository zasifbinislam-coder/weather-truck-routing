import { formatDuration, formatTime, LEVEL_COLORS, LEVELS, ROUTE_COLORS } from '../risk.js';

const MILE_FIELDS = ['low_miles', 'moderate_miles', 'high_miles', 'severe_miles', 'no_travel_miles'];

const ROWS = [
  ['Distance', (r) => `${Math.round(r.summary.distance_miles)} mi`],
  ['Drive time', (r) => formatDuration(r.summary.duration_hours)],
  ['Arrives', (r) => formatTime(r.arrival)],
  ['No Travel', (r) => `${Math.round(r.summary.no_travel_miles)} mi`],
  ['Severe', (r) => `${Math.round(r.summary.severe_miles)} mi`],
  ['High', (r) => `${Math.round(r.summary.high_miles)} mi`],
  ['Avg risk (0-4)', (r) => r.summary.avg_risk.toFixed(2)],
  ['Worst point', (r) => LEVELS[r.summary.max_level]],
];

/** Routes side by side, best first, so the numbers that decide the ranking can be read across. */
export default function RouteList({ plan, selectedId, onSelect }) {
  const column = (route) => (route.id === selectedId ? 'selected' : undefined);

  return (
    <section className="block">
      <p className="verdict">{plan.explanation}</p>
      {plan.routes.length < 3 && <p className="note">Found only {plan.routes.length} truck route(s) here.</p>}
      <table className="compare">
        <thead>
          <tr>
            <td />
            {plan.routes.map((route) => (
              <th key={route.id} className={column(route)}>
                <button aria-pressed={route.id === selectedId} onClick={() => onSelect(route.id)}>
                  <i style={{ background: ROUTE_COLORS[route.id] }} />
                  Route {route.id}
                </button>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">Miles by risk</th>
            {plan.routes.map((route) => (
              <td key={route.id} className={column(route)}>
                <span className="bar">
                  {MILE_FIELDS.map((field, level) => (
                    <span key={field} style={{ flexGrow: route.summary[field], background: LEVEL_COLORS[level] }} />
                  ))}
                </span>
              </td>
            ))}
          </tr>
          {ROWS.map(([label, value]) => (
            <tr key={label}>
              <th scope="row">{label}</th>
              {plan.routes.map((route) => (
                <td key={route.id} className={column(route)}>{value(route)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
