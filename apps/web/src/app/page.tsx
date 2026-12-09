"use client";

import { FormEvent, useState } from "react";

type TripIntent = {
  origin?: string | null;
  destination?: string | null;
  destination_strategy: "fixed" | "same_country_airports";
  earliest_departure?: string | null;
  latest_departure?: string | null;
  travel_window_label?: string | null;
  date_flexibility: string;
  trip_length_days?: number | null;
  trip_length_nights?: number | null;
  budget_total?: number | null;
  currency: string;
  budget_scope: string;
  preferred_airlines: string[];
  excluded_airlines: string[];
  avoid_layovers: boolean;
  max_stops?: number | null;
  preferred_departure_period?: string | null;
  preferred_arrival_period?: string | null;
  preferred_hotel_chains: string[];
  hotel_near_transit: boolean;
  must_haves: string[];
  nice_to_haves: string[];
  hard_constraints: string[];
  soft_preferences: string[];
  clarification_questions: string[];
  notes: string[];
  extraction_method: "ai" | "fallback";
};

type Recommendation = {
  destination: string;
  departure_date: string;
  return_date: string;
  origin_airport: string;
  arrival_airport: string;
  return_departure_airport: string;
  flight_price: number;
  hotel_name: string;
  hotel_price: number;
  total_price: number;
  currency: string;
  nights: number;
  booking_links: Record<string, string>;
  rationale: string;
};

type RecommendationResponse = {
  recommendations: Recommendation[];
  rejected_options: number;
  explored_departure_dates: number;
  explored_airport_pairs: number;
  explored_trip_lengths: number[];
  price_data_note: string;
};

type LiveSearchForm = {
  departureId: string;
  arrivalId: string;
  outboundDate: string;
  returnDate: string;
  destination: string;
  destinationCountry: string;
  originCountry: string;
  hotelCityCode: string;
  currency: string;
};

const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const examples = [
  "A week in Japan in March, flexible by a few days. Prefer evening nonstop flights.",
  "A long weekend in New York next month. I prefer Alaska or Delta and hotels near transit.",
  "Visit Paris for 8 days this fall. Keep flights and hotels under $2,000."
];

const emptySearch: LiveSearchForm = {
  departureId: "",
  arrivalId: "",
  outboundDate: "",
  returnDate: "",
  destination: "",
  destinationCountry: "",
  originCountry: "",
  hotelCityCode: "",
  currency: "USD"
};

function formatDate(value: string) {
  return new Date(`${value}T12:00:00`).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric"
  });
}

export default function Home() {
  const [request, setRequest] = useState("");
  const [loading, setLoading] = useState(false);
  const [searching, setSearching] = useState(false);
  const [result, setResult] = useState<TripIntent | null>(null);
  const [searchForm, setSearchForm] = useState<LiveSearchForm>(emptySearch);
  const [recommendations, setRecommendations] = useState<RecommendationResponse | null>(null);
  const [error, setError] = useState("");
  const [searchError, setSearchError] = useState("");

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!request.trim()) return;
    setLoading(true);
    setError("");
    setSearchError("");
    setRecommendations(null);
    setResult(null);

    try {
      const response = await fetch(`${apiUrl}/api/v1/trips/interpret`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ request })
      });
      if (!response.ok) {
        const body = await response.json().catch(() => null);
        throw new Error(body?.detail ?? "The trip assistant couldn't process that request.");
      }
      const intent: TripIntent = await response.json();
      setResult(intent);
      setSearchForm(current => ({
        ...current,
        destination: intent.destination ?? "",
        outboundDate: intent.earliest_departure ?? "",
        returnDate: ""
      }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
    } finally {
      setLoading(false);
    }
  }

  function updateSearchField(field: keyof LiveSearchForm, value: string) {
    setSearchForm(current => ({ ...current, [field]: value }));
  }

  async function handleLiveSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSearching(true);
    setSearchError("");
    setRecommendations(null);

    const payload = {
      departure_id: searchForm.departureId.trim().toUpperCase(),
      arrival_id: searchForm.arrivalId.trim().toUpperCase(),
      outbound_date: searchForm.outboundDate,
      return_date: searchForm.returnDate,
      destination: searchForm.destination.trim(),
      destination_country: searchForm.destinationCountry.trim(),
      origin_country: searchForm.originCountry.trim(),
      hotel_city_code: searchForm.hotelCityCode.trim().toUpperCase(),
      currency: searchForm.currency.trim().toUpperCase(),
      adults: 1,
      max_stops: result?.avoid_layovers ? 0 : result?.max_stops == null ? null : Math.min(result.max_stops, 2),
      excluded_airlines: result?.excluded_airlines ?? []
    };

    try {
      const response = await fetch(`${apiUrl}/api/v1/trips/live-recommendations`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      const body = await response.json().catch(() => null);
      if (!response.ok) {
        const detail = body?.detail;
        throw new Error(typeof detail === "string" ? detail : "Live search failed. Check the details and provider configuration.");
      }
      setRecommendations(body as RecommendationResponse);
    } catch (err) {
      setSearchError(err instanceof Error ? err.message : "Unable to search live prices.");
    } finally {
      setSearching(false);
    }
  }

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-6xl flex-col px-6 py-8 md:px-10">
      <header className="flex items-center justify-between">
        <a href="/" className="text-xl font-bold tracking-tight">✈ TravelSmart</a>
        <span className="rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-800">AI trip planner</span>
      </header>

      <section className="grid flex-1 items-center gap-12 py-16 lg:grid-cols-[1.05fr_.95fr]">
        <div>
          <p className="mb-4 text-sm font-semibold uppercase tracking-[.18em] text-emerald-700">Better dates. Better trips.</p>
          <h1 className="max-w-xl text-5xl font-semibold leading-[1.08] tracking-tight md:text-6xl">Your next trip, <span className="text-emerald-700">smarter.</span></h1>
          <p className="mt-6 max-w-lg text-lg leading-8 text-slate-600">Tell us where you want to go and what matters to you. TravelSmart will help find the dates, flights, stays, and rewards strategy that make the most sense.</p>
          <div className="mt-8 flex flex-wrap gap-2 text-sm text-slate-600">
            {["Flexible dates", "Flight + hotel value", "Airline preferences", "Points & miles"].map(item => <span key={item} className="rounded-full border border-slate-200 bg-white px-3 py-2">{item}</span>)}
          </div>
        </div>

        <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm md:p-8">
          <h2 className="text-2xl font-semibold">Where would you like to go?</h2>
          <p className="mt-2 text-sm leading-6 text-slate-500">Describe your ideal trip in your own words. You can refine the exact search details next.</p>
          <form onSubmit={handleSubmit} className="mt-6">
            <label htmlFor="trip-request" className="mb-2 block text-sm font-medium">Your trip idea</label>
            <textarea id="trip-request" value={request} onChange={e => setRequest(e.target.value)} placeholder="I'd love to visit Tokyo for about a week in March..." className="min-h-36 w-full resize-y rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm leading-6 outline-none transition focus:border-emerald-600 focus:ring-2 focus:ring-emerald-100" />
            <div className="mt-3 flex flex-wrap gap-2">
              {examples.map(example => <button key={example} type="button" onClick={() => setRequest(example)} className="rounded-full bg-slate-100 px-3 py-2 text-left text-xs text-slate-600 transition hover:bg-emerald-50 hover:text-emerald-800">{example}</button>)}
            </div>
            <button type="submit" disabled={loading || !request.trim()} className="mt-5 w-full rounded-xl bg-emerald-700 px-5 py-3.5 text-sm font-semibold text-white transition hover:bg-emerald-800 disabled:cursor-not-allowed disabled:opacity-50">{loading ? "Understanding your trip..." : "Understand my trip →"}</button>
          </form>
          {error && <p role="alert" className="mt-4 text-sm text-red-700">{error}</p>}

          {result && (
            <section className="mt-6 rounded-2xl border border-emerald-100 bg-emerald-50/70 p-4" aria-live="polite">
              <div className="flex items-center justify-between gap-3">
                <h3 className="font-semibold">Here&apos;s what I understood</h3>
                <span className="rounded-full bg-white px-2 py-1 text-[11px] font-medium text-emerald-800">{result.extraction_method === "ai" ? "AI interpreted" : "Demo fallback"}</span>
              </div>
              <dl className="mt-3 grid grid-cols-2 gap-3 text-sm">
                <div><dt className="text-slate-500">Destination</dt><dd className="font-medium">{result.destination ?? "Not specified"}</dd></div>
                <div><dt className="text-slate-500">Trip length</dt><dd className="font-medium">{result.trip_length_days ? `${result.trip_length_days} days` : "Flexible"}</dd></div>
                <div><dt className="text-slate-500">Travel window</dt><dd className="font-medium">{result.earliest_departure && result.latest_departure ? `${result.earliest_departure} – ${result.latest_departure}` : result.travel_window_label ?? "Not specified"} <span className="text-xs text-slate-500">({result.date_flexibility})</span></dd></div>
                <div><dt className="text-slate-500">Budget</dt><dd className="font-medium">{result.budget_total ? `${result.currency} ${result.budget_total.toLocaleString()} · ${result.budget_scope.replace("_", " ")}` : "Not specified"}</dd></div>
              </dl>
              <div className="mt-4 space-y-2 text-sm">
                <p><strong>Origin:</strong> {result.origin ?? "Not specified"}</p>
                <p><strong>Destination flexibility:</strong> Fixed destination; compare entry/exit airports within the same country</p>
                <p><strong>Stops:</strong> {result.avoid_layovers ? "Nonstop required" : result.max_stops === 0 ? "Prefer nonstop" : result.max_stops != null ? `Up to ${result.max_stops} stops` : "Flexible"}</p>
                <p><strong>Departure / arrival:</strong> {result.preferred_departure_period ?? "Any time"} / {result.preferred_arrival_period ?? "Any time"}</p>
                <p><strong>Airlines:</strong> {result.preferred_airlines.join(", ") || "No preference"}{result.excluded_airlines.length > 0 ? ` · Excluding ${result.excluded_airlines.join(", ")}` : ""}</p>
                <p><strong>Hotel:</strong> {result.preferred_hotel_chains.join(", ") || "Any chain"}{result.hotel_near_transit ? " · Near public transit" : ""}</p>
                {result.hard_constraints.length > 0 && <p><strong>Must-haves:</strong> {result.hard_constraints.join(", ")}</p>}
                {result.soft_preferences.length > 0 && <p><strong>Preferences:</strong> {result.soft_preferences.join(", ")}</p>}
                {result.clarification_questions.length > 0 && <div className="mt-3 rounded-xl bg-white p-3"><strong>Let&apos;s clarify:</strong><ul className="mt-1 list-disc pl-5">{result.clarification_questions.map((question, index) => <li key={index}>{question}</li>)}</ul></div>}
              </div>
            </section>
          )}
        </div>
      </section>

      {result && (
        <section className="mb-14 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm md:p-8">
          <div className="max-w-2xl">
            <p className="text-sm font-semibold uppercase tracking-[.15em] text-emerald-700">Next step</p>
            <h2 className="mt-2 text-2xl font-semibold">Find flight + hotel options</h2>
            <p className="mt-2 text-sm leading-6 text-slate-600">Enter the exact dates and airport codes for this live search. Flexible date-window exploration is a separate step; this search checks the dates you choose and ranks matching flight + hotel offers by total price.</p>
          </div>

          <form onSubmit={handleLiveSearch} className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <div>
              <label htmlFor="departure-id" className="mb-1.5 block text-sm font-medium">Origin airport code</label>
              <input id="departure-id" required minLength={3} maxLength={4} value={searchForm.departureId} onChange={e => updateSearchField("departureId", e.target.value)} placeholder="SEA" className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm uppercase outline-none focus:border-emerald-600" />
            </div>
            <div>
              <label htmlFor="arrival-id" className="mb-1.5 block text-sm font-medium">Destination airport code</label>
              <input id="arrival-id" required minLength={3} maxLength={80} value={searchForm.arrivalId} onChange={e => updateSearchField("arrivalId", e.target.value)} placeholder="HND" className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm uppercase outline-none focus:border-emerald-600" />
            </div>
            <div>
              <label htmlFor="hotel-city-code" className="mb-1.5 block text-sm font-medium">Hotel city code (IATA)</label>
              <input id="hotel-city-code" required minLength={3} maxLength={3} value={searchForm.hotelCityCode} onChange={e => updateSearchField("hotelCityCode", e.target.value)} placeholder="TYO" className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm uppercase outline-none focus:border-emerald-600" />
            </div>
            <div>
              <label htmlFor="outbound-date" className="mb-1.5 block text-sm font-medium">Departure date</label>
              <input id="outbound-date" required type="date" value={searchForm.outboundDate} onChange={e => updateSearchField("outboundDate", e.target.value)} className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm outline-none focus:border-emerald-600" />
            </div>
            <div>
              <label htmlFor="return-date" className="mb-1.5 block text-sm font-medium">Return date</label>
              <input id="return-date" required type="date" min={searchForm.outboundDate || undefined} value={searchForm.returnDate} onChange={e => updateSearchField("returnDate", e.target.value)} className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm outline-none focus:border-emerald-600" />
            </div>
            <div>
              <label htmlFor="currency" className="mb-1.5 block text-sm font-medium">Currency</label>
              <select id="currency" value={searchForm.currency} onChange={e => updateSearchField("currency", e.target.value)} className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-emerald-600">
                <option value="USD">USD</option><option value="EUR">EUR</option><option value="GBP">GBP</option><option value="JPY">JPY</option><option value="CAD">CAD</option>
              </select>
            </div>
            <div>
              <label htmlFor="destination" className="mb-1.5 block text-sm font-medium">Destination city</label>
              <input id="destination" required value={searchForm.destination} onChange={e => updateSearchField("destination", e.target.value)} placeholder="Tokyo" className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm outline-none focus:border-emerald-600" />
            </div>
            <div>
              <label htmlFor="destination-country" className="mb-1.5 block text-sm font-medium">Destination country</label>
              <input id="destination-country" required value={searchForm.destinationCountry} onChange={e => updateSearchField("destinationCountry", e.target.value)} placeholder="Japan" className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm outline-none focus:border-emerald-600" />
            </div>
            <div>
              <label htmlFor="origin-country" className="mb-1.5 block text-sm font-medium">Origin country</label>
              <input id="origin-country" required value={searchForm.originCountry} onChange={e => updateSearchField("originCountry", e.target.value)} placeholder="United States" className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm outline-none focus:border-emerald-600" />
            </div>
            <div className="sm:col-span-2 lg:col-span-3">
              <button type="submit" disabled={searching} className="w-full rounded-xl bg-emerald-700 px-5 py-3.5 text-sm font-semibold text-white transition hover:bg-emerald-800 disabled:cursor-not-allowed disabled:opacity-50">{searching ? "Searching live providers..." : "Search live flight + hotel prices →"}</button>
            </div>
          </form>
          {searchError && <p role="alert" className="mt-4 rounded-xl bg-red-50 p-3 text-sm text-red-700">{searchError}</p>}

          {recommendations && (
            <div className="mt-8" aria-live="polite">
              <div className="flex flex-wrap items-end justify-between gap-3">
                <div><h3 className="text-xl font-semibold">Recommended trip options</h3><p className="mt-1 text-sm text-slate-500">{recommendations.recommendations.length} matched option(s) · {recommendations.rejected_options} quote(s) filtered out</p></div>
                <p className="text-sm text-slate-500">Sorted by combined price</p>
              </div>
              {recommendations.recommendations.length === 0 ? (
                <p className="mt-4 rounded-2xl bg-slate-50 p-5 text-sm text-slate-600">No complete flight + hotel matches were found for these dates. Try another airport or date range.</p>
              ) : (
                <div className="mt-4 grid gap-4 md:grid-cols-2">
                  {recommendations.recommendations.map((option, index) => (
                    <article key={`${option.departure_date}-${option.arrival_airport}-${option.hotel_name}-${index}`} className="rounded-2xl border border-slate-200 p-5">
                      <div className="flex items-start justify-between gap-3">
                        <div><p className="text-sm font-semibold text-emerald-700">{option.destination}</p><h4 className="mt-1 text-lg font-semibold">{formatDate(option.departure_date)} – {formatDate(option.return_date)}</h4><p className="mt-1 text-xs text-slate-500">{option.nights} nights · {option.origin_airport} → {option.arrival_airport} / return from {option.return_departure_airport}</p></div>
                        <p className="whitespace-nowrap text-xl font-bold">{option.currency} {option.total_price.toLocaleString(undefined, { maximumFractionDigits: 2 })}</p>
                      </div>
                      <div className="mt-4 space-y-1 text-sm text-slate-600"><p>Flight: {option.currency} {option.flight_price.toLocaleString()}</p><p>Hotel: {option.hotel_name} · {option.currency} {option.hotel_price.toLocaleString()}</p></div>
                      {Object.entries(option.booking_links).length > 0 && <div className="mt-4 flex gap-3 text-sm font-medium">{Object.entries(option.booking_links).map(([kind, url]) => <a key={kind} href={url} target="_blank" rel="noreferrer" className="text-emerald-700 underline underline-offset-2">{kind === "flight" ? "Book flight" : "Book hotel"}</a>)}</div>}
                    </article>
                  ))}
                </div>
              )}
              <p className="mt-4 text-xs leading-5 text-slate-500">{recommendations.price_data_note} Provider prices and availability can change before booking.</p>
            </div>
          )}
        </section>
      )}

      <footer className="border-t border-slate-200 py-5 text-xs text-slate-500">TravelSmart · Plan flexibly. Travel wisely.</footer>
    </main>
  );
}
