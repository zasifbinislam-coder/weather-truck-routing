import { useCallback, useRef, useState } from 'react';
import { planTrip } from './api.js';
import CheckpointTable from './components/CheckpointTable.jsx';
import ForecastSlider from './components/ForecastSlider.jsx';
import MapView from './components/MapView.jsx';
import RouteList from './components/RouteList.jsx';
import TripForm from './components/TripForm.jsx';

export default function App() {
  const [plan, setPlan] = useState(null);
  const [selectedId, setSelectedId] = useState(null);
  const [focus, setFocus] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [hour, setHour] = useState(0);
  const [metric, setMetric] = useState('risk');
  const [showHeat, setShowHeat] = useState(true);
  const inFlight = useRef(null);

  async function submit(trip) {
    inFlight.current?.abort();
    const controller = new AbortController();
    inFlight.current = controller;
    setLoading(true);
    setError('');
    try {
      const result = await planTrip(trip, controller.signal);
      setPlan(result);
      setSelectedId(result.recommended_id);
      setFocus(null);
      setHour(0);
    } catch (e) {
      if (e.name !== 'AbortError') setError(e.message);
    } finally {
      if (inFlight.current === controller) setLoading(false);
    }
  }

  const select = useCallback((id) => {
    setSelectedId(id);
    setFocus(null);
  }, []);

  const selected = plan?.routes.find((r) => r.id === selectedId);

  return (
    <div className="layout">
      <aside>
        <header>
          <h1>Haul Weather</h1>
          <p>Truck routes checked against the forecast for when you get there.</p>
        </header>
        <TripForm loading={loading} onSubmit={submit} />
        {error && <p className="error" role="alert">{error}</p>}
        {plan && <RouteList plan={plan} selectedId={selectedId} onSelect={select} />}
        {selected && <CheckpointTable route={selected} onPick={setFocus} />}
      </aside>
      <main>
        <MapView plan={plan} selectedId={selectedId} onSelect={select} focus={focus}
                 hour={hour} metric={metric} showHeat={showHeat} />
        {plan && (
          <ForecastSlider heatmap={plan.heatmap} hour={hour} setHour={setHour} metric={metric}
                          setMetric={setMetric} show={showHeat} setShow={setShowHeat} />
        )}
      </main>
    </div>
  );
}
