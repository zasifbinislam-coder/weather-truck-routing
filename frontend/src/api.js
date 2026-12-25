async function request(url, options) {
  const response = await fetch(url, options);
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.error || `Request failed (${response.status}).`);
  return body;
}

export const searchPlaces = (query, signal) =>
  request(`/api/places?q=${encodeURIComponent(query)}`, { signal });

const postPlan = (body, signal) =>
  request('/api/plan', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  });

const pause = (ms, signal) =>
  new Promise((resolve, reject) => {
    const timer = setTimeout(resolve, ms);
    signal?.addEventListener('abort', () => {
      clearTimeout(timer);
      reject(new DOMException('Aborted', 'AbortError'));
    });
  });

/** Fetch forecasts from this browser, keeping under the free limit of 600 locations a minute. */
async function fetchWeather(requests, signal) {
  const forecasts = {};
  let spent = 0;
  for (const { url, keys } of requests) {
    if (spent + keys.length > 550) {
      await pause(61_000, signal);
      spent = 0;
    }
    spent += keys.length;
    const response = await fetch(url, { signal });
    const data = await response.json();
    if (!response.ok) throw new Error(`Weather service: ${data.reason || response.status}`);
    const locations = Array.isArray(data) ? data : [data];
    keys.forEach((key, i) => (forecasts[key] = locations[i].hourly));
  }
  return forecasts;
}

/**
 * The server normally gets the weather itself. When its shared IP is over the provider's limit it answers
 * with the requests it needs, and the browser fetches them and sends the results back.
 */
export async function planTrip(trip, signal) {
  let result = await postPlan(trip, signal);
  if (result.need_weather) {
    const weather = await fetchWeather(result.need_weather, signal);
    result = await postPlan({ ...trip, weather }, signal);
    if (result.need_weather) throw new Error('The weather data could not be loaded. Try again.');
  }
  return result;
}
