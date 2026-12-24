async function request(url, options) {
  const response = await fetch(url, options);
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.error || `Request failed (${response.status}).`);
  return body;
}

export const searchPlaces = (query, signal) =>
  request(`/api/places?q=${encodeURIComponent(query)}`, { signal });

export const planTrip = (trip, signal) =>
  request('/api/plan', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(trip),
    signal,
  });
