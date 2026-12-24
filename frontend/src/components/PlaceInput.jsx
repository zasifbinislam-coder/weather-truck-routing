import { useEffect, useId, useState } from 'react';
import { searchPlaces } from '../api.js';

/** Text box with suggestions. `value` is free text, or a picked place with coordinates. */
export default function PlaceInput({ label, value, onChange }) {
  const [results, setResults] = useState([]);
  const [open, setOpen] = useState(false);
  const listId = useId();
  const text = typeof value === 'string' ? value : value.label;

  useEffect(() => {
    if (!open || text.trim().length < 3) return setResults([]);
    const controller = new AbortController();
    const timer = setTimeout(() => {
      searchPlaces(text, controller.signal)
        .then((data) => setResults(data.results))
        .catch(() => {}); // suggestions are optional; the server also accepts free text
    }, 300);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [text, open]);

  return (
    <div className="field place">
      <label htmlFor={listId}>{label}</label>
      <input
        id={listId}
        value={text}
        required
        autoComplete="off"
        placeholder="City or address"
        onChange={(event) => {
          onChange(event.target.value);
          setOpen(true);
        }}
        onBlur={() => setTimeout(() => setOpen(false), 150)}
      />
      {open && results.length > 0 && (
        <ul className="suggestions">
          {results.map((place) => (
            <li key={`${place.lat},${place.lon}`}>
              <button
                type="button"
                onClick={() => {
                  onChange(place);
                  setOpen(false);
                }}
              >
                {place.label}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
