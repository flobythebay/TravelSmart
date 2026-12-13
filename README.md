# TravelSmart ✈️

**AI-powered travel planning that finds the best way to take the trip you want.**

TravelSmart turns flexible travel ideas into ranked trip options by combining flight schedules, hotel prices, traveler preferences, and (eventually) loyalty points and miles.

## Product vision

A traveler can describe a trip in natural language, including approximate dates and trip length. TravelSmart should:
1. Use AI to turn natural-language requests into structured trip preferences.
2. Search multiple date combinations for flights and hotels.
3. Optimize the **combined trip cost**, not just the cheapest flight.
4. Respect hard requirements and rank softer preferences (airline, departure time, stops, hotel location).
5. Explain trade-offs using verified provider results.
6. Grow into rewards optimization: compare cash fares with award availability, points, transfer ratios, taxes, and fees.

## Engineering principles

- **AI for understanding and explanations; code for truth.** LLMs extract intent and explain verified results. Deterministic services calculate totals, enforce constraints, and rank options.
- Never invent prices, schedules, award availability, transfer ratios, or hotel inventory.
- Distinguish hard constraints from flexible preferences.
- Show total cash cost and points used separately; do not treat points as cash.
- Keep secrets server-side. Never collect full payment-card numbers or account passwords.
- Start as a modular backend with a background worker, not a fleet of microservices.

## Initial stack

| Area | Technology |
|---|---|
| Web | Next.js, React, TypeScript |
| API / AI orchestration | Python, FastAPI, Pydantic |
| LLM integration | OpenAI API (optional via environment variable) |
| Data | PostgreSQL (infrastructure scaffolded; persistence not wired yet) |
| Cache / jobs | Redis, Celery (planned) |
| Local development | Docker Compose |
| CI | GitHub Actions |

## Repository layout

```
apps/web/             Next.js application
services/api/         FastAPI application and trip-planning domain
services/worker/      Background price-search jobs (planned)
packages/shared/      Shared contracts (planned)
infra/                Infrastructure (planned)
.github/workflows/    CI workflows
```

## Getting started

Prerequisites: Node.js 22+, Python 3.12+, and Docker Desktop (optional).

1. Copy `.env.example` to `.env`. Add an `OPENAI_API_KEY` to enable AI extraction; without it, the API uses a basic deterministic fallback.
2. Start local infrastructure: `docker compose up -d db redis`.
3. Start the API:
   ```bash
   cd services/api
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   uvicorn app.main:app --reload --port 8000
   ```
4. In another terminal, start the web app:
   ```bash
   cd apps/web
   npm install
   npm run dev
   ```
5. Open http://localhost:3000. API docs are at http://localhost:8000/docs.

## Current MVP scope

- Natural-language trip request form.
- Structured trip-preference schema with origin, destination, date windows, trip duration, budget scope, airline and hotel preferences.
- AI-assisted extraction with a deterministic fallback.
- Separate hard constraints from soft preferences (for example, "nonstop only" versus "prefer nonstop").
- Clarification questions when key details such as destination, travel year, or budget scope are missing.
- Date handling that preserves broad windows like "March 2027" instead of inventing a specific day.
- API health and trip-intent endpoints.
- Destination-constrained price optimization: the destination remains fixed while provider quotes may use different arrival and return airports within the same destination country.
- A deterministic price-exploration endpoint that searches across supplied departure-date windows and trip lengths, compares same-country arrival/return airport pairs, joins matching flight + hotel quotes, and ranks complete-trip cost while preserving source booking URLs.
- Search constraints for earliest/latest departure, minimum/maximum nights, origin, destination country, currency, stop count, and optional fixed destination airport. Results summarize how many departure dates, airport pairs, and trip lengths were represented in matching quotes.

The current trip-intent interpreter can identify explicit dates and date ranges, broad month/season windows, trip length, budget scope, airline exclusions/preferences, stop limits, departure/arrival periods, and hotel transit/chain preferences. It also returns clarification questions when information is missing. Live provider support is partially connected: SerpApi-backed Google Flights search and an optional Amadeus hotel-offer adapter can supply live quotes to the combined-cost endpoint. The Amadeus adapter searches hotels by IATA city code and requested stay dates, then normalizes the lowest valid offer per hotel. Provider credentials are optional for local development; callers can continue supplying normalized hotel quotes directly. Flexible multi-date collection, persisted accounts, price alerts, and award inventory remain future milestones. Live provider results depend on API access and may change before booking; TravelSmart does not guarantee final prices or availability.

## Roadmap

1. **Foundation:** web app, API, schemas, local infrastructure, CI.
2. **Trip understanding:** natural-language extraction and editable structured preferences.
3. **Provider integrations:** live flight and accommodation search with normalized results.
4. **Optimization:** connect provider searches to the date-window and combined flight + hotel exploration engine.
5. **Rewards:** loyalty profiles, award search, transfer-partner rules, redemption valuation.
6. **Personalization:** saved trips, alerts, and conversational refinement.

## Security

Do not commit `.env`, API keys, provider credentials, or personal loyalty account login credentials. Points balances can be entered manually; future integrations should use authorized provider flows and minimum necessary data.


### Price exploration API

`POST /api/v1/trips/recommendations` accepts a batch of normalized flight and hotel quotes plus exploration constraints. For example, set `earliest_departure` / `latest_departure` and `min_nights` / `max_nights` to compare a flexible travel window. With `allow_same_country_airports: true` (the default), both the arrival airport and the return-departure airport may vary, but both must remain in `destination_country`. Set `allow_same_country_airports: false` and `preferred_destination_airport` to pin the arrival airport.

The response ranks matched flight + hotel combinations by their combined price and includes `explored_departure_dates`, `explored_airport_pairs`, and `explored_trip_lengths` so the UI can explain the search breadth. Booking URLs are passed through from the quote source; TravelSmart does not manufacture booking links. Quotes are not treated as live or verified unless a provider integration supplies them.


### Live flight + hotel recommendations

`POST /api/v1/trips/live-recommendations` searches round-trip flights through SerpApi and combines them with hotel quotes for the exact requested check-in/check-out dates. Provide either:

- `hotel_quotes`: normalized hotel quotes supplied by the caller; or
- `hotel_city_code`: a three-letter IATA city code (for example, `TYO`) to fetch offers from Amadeus.

For Amadeus live hotel search, configure `AMADEUS_API_KEY` and `AMADEUS_API_SECRET`. The default `AMADEUS_API_BASE_URL` is the Amadeus test environment; use `https://api.amadeus.com` for production credentials. The API currently searches a bounded set of up to 100 hotel IDs returned for the city. Hotel offers are normalized to the lowest valid total price for each hotel. Set `SERPAPI_API_KEY` for live flight search. Without the relevant provider credentials, the endpoint returns a clear service error rather than fabricated prices.

Example request using provider-backed hotel search:

```json
{
  "departure_id": "SEA",
  "arrival_id": "HND",
  "outbound_date": "2027-04-01",
  "return_date": "2027-04-10",
  "destination": "Tokyo",
  "destination_country": "Japan",
  "origin_country": "United States",
  "hotel_city_code": "TYO",
  "currency": "USD",
  "adults": 1
}
```

The endpoint ranks matching flight + hotel combinations by total cash price. The current Amadeus adapter does not yet attach a direct hotel booking URL, so only booking links returned by a provider are exposed in recommendation results.

### Frontend live-search flow

After interpreting a trip description, the web app presents a live-search form for the exact outbound and return dates, origin and destination airport codes, destination city/country, origin country, and Amadeus hotel city code. Submitting the form calls `POST /api/v1/trips/live-recommendations` and displays complete flight + hotel matches sorted by combined price. Provider booking URLs are shown only when a provider supplies them.

The live search currently checks one exact date pair and one selected airport pair; it does not yet automatically explore every date in a flexible month or discover airport codes from city names. Configure `SERPAPI_API_KEY` for flights and `AMADEUS_API_KEY` / `AMADEUS_API_SECRET` for hotel offers. A successful intent interpretation does not imply live provider credentials are configured.


### Search constraints and coverage metrics

The live recommendation request accepts `excluded_airlines` as a hard constraint. Any returned itinerary containing an excluded carrier is removed before flight + hotel matching; preferred airlines remain preferences and are not treated as exclusions. The frontend forwards the exclusions extracted from the trip description.

The deterministic quote explorer reports departure-date, airport-pair, and trip-length coverage from eligible flight quotes, even when no hotel quote matches those flights. This distinguishes the breadth of flight quotes evaluated from the number of complete trip recommendations produced.


### Live search input validation

The live search API validates airport identifiers as 3–4 character alphanumeric codes and currency values as three-letter alphabetic codes. Invalid values are rejected at request validation rather than being sent to the flight provider.
