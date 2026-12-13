import os
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from app.schemas import InterpretTripRequest, TripIntent
from app.trip_interpreter import interpret_trip
from app.pricing import FlightQuote, HotelQuote, TripPriceSearchRequest, TripPriceSearchResponse, recommend_trip_options
from app.flight_provider import FlightProviderError, search_google_flights
from app.flight_normalizer import normalize_serpapi_flights
from app.hotel_provider import HotelProviderError, search_amadeus_hotels
from datetime import date
from pydantic import BaseModel, Field

app = FastAPI(title="TravelSmart API", version="0.1.0", description="AI-assisted flexible travel planning API.")
app.add_middleware(CORSMiddleware, allow_origins=[x.strip() for x in os.getenv("CORS_ORIGINS","http://localhost:3000").split(",")], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

@app.get("/health")
def health() -> dict[str, str]:
    return {"status":"ok","service":"travelsmart-api"}

@app.post("/api/v1/trips/interpret", response_model=TripIntent)
def interpret_trip_request(payload: InterpretTripRequest) -> TripIntent:
    return interpret_trip(payload.request)


@app.post("/api/v1/trips/recommendations", response_model=TripPriceSearchResponse)
def recommend_trip_prices(payload: TripPriceSearchRequest) -> TripPriceSearchResponse:
    """Explore supplied date, duration, and same-country airport quotes by total cost."""
    return recommend_trip_options(payload)


@app.get("/api/v1/flights/search")
def search_flights(
    departure_id: str = Query(min_length=3, max_length=80),
    arrival_id: str = Query(min_length=3, max_length=80),
    outbound_date: str = Query(pattern=r"^\d{4}-\d{2}-\d{2}$"),
    return_date: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    currency: str = Query(default="USD", min_length=3, max_length=3),
    adults: int = Query(default=1, ge=1, le=9),
    max_stops: int | None = Query(default=None, ge=0, le=2),
) -> dict:
    """Search Google Flights through SerpApi; results are provider-sourced and may change."""
    try:
        provider_payload = search_google_flights(
            departure_id=departure_id,
            arrival_id=arrival_id,
            outbound_date=outbound_date,
            return_date=return_date,
            currency=currency,
            adults=adults,
            stops=None if max_stops is None else max_stops + 1,
        )
        flights = normalize_serpapi_flights(provider_payload, currency=currency)
        return {
            "source": "serpapi_google_flights",
            "currency": currency.upper(),
            "result_count": len(flights),
            "flights": [flight.model_dump() for flight in flights],
        }
    except FlightProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


class LiveFlightHotelSearchRequest(BaseModel):
    departure_id: str = Field(min_length=3, max_length=4, pattern=r"^[A-Za-z0-9]{3,4}$")
    arrival_id: str = Field(min_length=3, max_length=4, pattern=r"^[A-Za-z0-9]{3,4}$")
    outbound_date: date
    return_date: date
    destination: str = Field(min_length=1, max_length=120)
    destination_country: str = Field(min_length=2, max_length=80)
    origin_country: str = Field(min_length=2, max_length=80)
    currency: str = Field(default="USD", min_length=3, max_length=3, pattern=r"^[A-Za-z]{3}$")
    adults: int = Field(default=1, ge=1, le=9)
    max_stops: int | None = Field(default=None, ge=0, le=2)
    excluded_airlines: list[str] = Field(default_factory=list, max_length=20)
    min_nights: int | None = Field(default=None, ge=1, le=89)
    max_nights: int | None = Field(default=None, ge=1, le=89)
    hotel_quotes: list[HotelQuote] = Field(default_factory=list, max_length=500)
    hotel_city_code: str | None = Field(default=None, min_length=3, max_length=3)

@app.post("/api/v1/trips/live-recommendations", response_model=TripPriceSearchResponse)
def recommend_live_flight_hotel_options(payload: LiveFlightHotelSearchRequest) -> TripPriceSearchResponse:
    """Search live flights and hotel offers (or supplied hotel quotes), then rank total cost."""
    if payload.return_date <= payload.outbound_date:
        raise HTTPException(status_code=422, detail="Return date must be after outbound date")
    try:
        provider_payload = search_google_flights(
            departure_id=payload.departure_id,
            arrival_id=payload.arrival_id,
            outbound_date=payload.outbound_date.isoformat(),
            return_date=payload.return_date.isoformat(),
            currency=payload.currency,
            adults=payload.adults,
            stops=None if payload.max_stops is None else payload.max_stops + 1,
        )
    except FlightProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    hotel_quotes = payload.hotel_quotes
    if not hotel_quotes:
        if not payload.hotel_city_code:
            raise HTTPException(status_code=422, detail="Provide hotel_quotes or a hotel_city_code (IATA city code) for live hotel search.")
        try:
            hotel_quotes = search_amadeus_hotels(
                city_code=payload.hotel_city_code,
                check_in=payload.outbound_date,
                check_out=payload.return_date,
                adults=payload.adults,
                currency=payload.currency,
            )
        except HotelProviderError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        if not hotel_quotes:
            return TripPriceSearchResponse(
                recommendations=[], rejected_options=0, explored_departure_dates=0,
                explored_airport_pairs=0, explored_trip_lengths=[],
                price_data_note="No hotel offers were returned for the requested city and dates.",
            )

    normalized = normalize_serpapi_flights(provider_payload, currency=payload.currency)
    flight_quotes = []
    excluded_airlines = {name.strip().casefold() for name in payload.excluded_airlines if name.strip()}
    for flight in normalized:
        # Exclusions are hard constraints; preferred airlines remain ranking preferences.
        if excluded_airlines and any(airline.casefold() in excluded_airlines for airline in flight.airlines):
            continue
        # Google Flights round-trip results list outbound segments followed by return segments.
        if len(flight.segments) < 2:
            continue
        outbound_segments = [
            segment for segment in flight.segments
            if segment.departure_time and segment.departure_time[:10] < payload.return_date.isoformat()
        ]
        return_segments = [
            segment for segment in flight.segments
            if segment.departure_time and segment.departure_time[:10] >= payload.return_date.isoformat()
        ]
        # Fall back to itinerary endpoints if provider timestamps are absent.
        destination_segment = outbound_segments[-1] if outbound_segments else flight.segments[0]
        return_origin_segment = return_segments[0] if return_segments else flight.segments[-1]
        flight_quotes.append(FlightQuote(
            departure_date=payload.outbound_date,
            return_date=payload.return_date,
            origin_airport=flight.departure_airport,
            arrival_airport=destination_segment.arrival_airport,
            return_departure_airport=return_origin_segment.departure_airport,
            arrival_country=payload.destination_country,
            return_departure_country=payload.destination_country,
            price=flight.price,
            currency=flight.currency,
            stops=flight.stops,
        ))
    if not flight_quotes:
        return TripPriceSearchResponse(
            recommendations=[],
            rejected_options=0,
            explored_departure_dates=0,
            explored_airport_pairs=0,
            explored_trip_lengths=[],
            price_data_note="No usable round-trip flight itineraries were returned; hotel quotes were not ranked.",
        )
    return recommend_trip_options(TripPriceSearchRequest(
        destination=payload.destination,
        destination_country=payload.destination_country,
        origin_airport=payload.departure_id,
        currency=payload.currency,
        earliest_departure=payload.outbound_date,
        latest_departure=payload.outbound_date,
        min_nights=payload.min_nights,
        max_nights=payload.max_nights,
        flight_quotes=flight_quotes,
        hotel_quotes=hotel_quotes,
    ))
