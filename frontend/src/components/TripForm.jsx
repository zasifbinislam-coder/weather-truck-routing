import { useState } from 'react';
import PlaceInput from './PlaceInput.jsx';

/** A `datetime-local` value for the next full hour. */
function nextHour() {
  const date = new Date(Date.now() + 3600_000);
  date.setMinutes(0, 0, 0);
  return new Date(date - date.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
}

export default function TripForm({ loading, onSubmit }) {
  const [origin, setOrigin] = useState('Chicago, IL');
  const [destination, setDestination] = useState('Denver, CO');
  const [departure, setDeparture] = useState(nextHour);
  const [load, setLoad] = useState('42000');
  const [spacing, setSpacing] = useState('25');

  function submit(event) {
    event.preventDefault();
    onSubmit({
      origin,
      destination,
      departure: new Date(departure).toISOString(),
      load_weight_lb: Number(load),
      interval_miles: Number(spacing),
    });
  }

  return (
    <form className="block" onSubmit={submit}>
      <PlaceInput label="Origin" value={origin} onChange={setOrigin} />
      <PlaceInput label="Destination" value={destination} onChange={setDestination} />
      <div className="field">
        <label htmlFor="departure">Departure (your local time)</label>
        <input id="departure" type="datetime-local" required value={departure}
               onChange={(e) => setDeparture(e.target.value)} />
      </div>
      <div className="row">
        <div className="field">
          <label htmlFor="load">Load weight (lb)</label>
          <input id="load" type="number" min="0" max="200000" required value={load}
                 onChange={(e) => setLoad(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="interval">Check weather every</label>
          <select id="interval" value={spacing} onChange={(e) => setSpacing(e.target.value)}>
            <option value="10">10 miles</option>
            <option value="25">25 miles</option>
            <option value="50">50 miles</option>
          </select>
        </div>
      </div>
      <button className="primary" disabled={loading}>
        {loading ? 'Checking the road…' : 'Check routes'}
      </button>
      {loading && <p className="note">Long trips with 10-mile sampling can take up to two minutes.</p>}
    </form>
  );
}
