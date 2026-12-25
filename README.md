# Haul Weather

A React + Django app for truck drivers. It compares routes using the forecast for the hour you will actually reach
each point, applies the wind, rain, snow and load rules, and tells you which route to take.

## Run locally

Needs Python 3.12+ and Node 22+. No API keys.

```bash
python3 -m venv backend/.venv && source backend/.venv/bin/activate
pip install -r backend/requirements.txt
(cd frontend && npm ci && npm run build)
cd backend && python manage.py collectstatic --noinput && python manage.py runserver
```

Open http://localhost:8000. For frontend work, run `DJANGO_DEBUG=1 python manage.py runserver` and `npm run dev`.

Tests: `cd backend && python manage.py test`

## Deploy

`render.yaml` describes one web service that builds the React app and serves it from Django.

## How it works

1. Geocoding: Photon, falling back to Nominatim and Open-Meteo if it cannot be reached.
2. Routing: Valhalla with truck costing.
3. Sampling: a checkpoint every 10, 25 or 50 miles. Its arrival time comes from the router's per-manoeuvre
   durations, not from an average speed.
4. Weather: Open-Meteo hourly forecast. Rain and snow are totals for the preceding hour, so they are read from
   the hour mark after the arrival time; wind is read from the nearest hour.
5. Risk: the worst of wind, rain and snow, then the load rules (`planner/services/risk.py`).
6. Recommendation: routes are compared on No Travel miles, Severe miles, High miles, average risk, then travel
   time (`planner/services/recommend.py`). Each checkpoint stands for the road halfway to its neighbours.
7. Heatmap: all 49 hourly frames for a grid along the corridor are sent with the plan, so the slider redraws a
   canvas without any network call.

```
backend/planner/services/   geocoding, routing, weather, risk, recommend, planner
frontend/src/               App, components (form, map, heat layer, slider, route list, table)
```

## Decisions I made where the brief was silent

- No Travel ranks above Severe. The brief's preference list omits it, but it is the worse condition.
- Band edges are half-open (25 mph is Moderate). Exactly 1.00 in/hr rain or 3.0 in/hr snow stays Severe, since
  No Travel is written as strictly greater.
- Wind rules use sustained wind. Gusts are shown in each checkpoint but do not change the level.

## Three routes

Routing APIs often return fewer than three alternatives. The app then routes through points offset to the side of the
main route and keeps a result only if it differs enough, is at most 60% slower and has no out-and-back spur. If no
third route passes, the app says so.

The public Valhalla server rejects requests over 1,500 km, so longer trips are cut into pieces along a guide route
from OSRM and each piece is routed for trucks. Over long distances the alternatives therefore follow car-route guides.

## Limitations

- Public demo servers (Valhalla, OSRM, Photon, OpenStreetMap tiles) have fair-use limits. Production would need
  hosted or paid services.
- Open-Meteo's free tier counts each location per minute. Requests are paced, so very long trips at 10-mile sampling
  take up to two minutes.
- Trips are limited to 2,800 miles straight-line, departing within the next 12 days.
- Arrival times assume continuous driving: no hours-of-service breaks or live traffic.
- If the host's shared IP has used up Open-Meteo's daily allowance, the server replies with the forecast requests
  it needs; the browser fetches them and posts them back. That data is used for that one response only.
- Caching is in memory and resets when the server restarts.
