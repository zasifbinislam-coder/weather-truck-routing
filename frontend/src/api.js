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

/** One weather request. The free tier allows 600 locations a minute, so wait out that limit when we hit it. */
async function getForecast(url, signal) {
  for (let attempt = 1; ; attempt += 1) {
    const response = await fetch(url, { signal });
    const data = await response.json();
    if (response.ok) return data;
    if (attempt > 2 || !/minutely/i.test(data.reason)) {
      throw new Error(`Weather service: ${data.reason || response.status}`);
    }
    await pause(61_000, signal);
  }
}

async function fetchWeather(requests, signal) {
  const forecasts = {};
  for (const { url, keys } of requests) {
    const data = await getForecast(url, signal);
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
