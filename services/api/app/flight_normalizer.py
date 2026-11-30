"""Normalize provider-specific Google Flights payloads into TravelSmart's contract."""
from typing import Any

from pydantic import BaseModel, Field


class NormalizedFlightSegment(BaseModel):
    departure_airport: str
    departure_airport_name: str | None = None
    departure_time: str | None = None
    arrival_airport: str
    arrival_airport_name: str | None = None
    arrival_time: str | None = None
    airline: str | None = None
    flight_number: str | None = None
    duration_minutes: int | None = Field(default=None, ge=0)


class NormalizedFlight(BaseModel):
    source: str = "serpapi_google_flights"
    price: float = Field(gt=0)
    currency: str
    trip_type: str | None = None
    total_duration_minutes: int | None = Field(default=None, ge=0)
    stops: int = Field(ge=0)
    departure_airport: str
    arrival_airport: str
    departure_time: str | None = None
    arrival_time: str | None = None
    airlines: list[str] = Field(default_factory=list)
    segments: list[NormalizedFlightSegment] = Field(min_length=1)
    booking_token: str | None = None


def normalize_serpapi_flights(payload: dict[str, Any], currency: str = "USD") -> list[NormalizedFlight]:
    """Normalize best/other itinerary arrays; skip incomplete or unusable entries."""
    normalized: list[NormalizedFlight] = []
    seen_tokens: set[str] = set()

    for group in ("best_flights", "other_flights"):
        itineraries = payload.get(group)
        if not isinstance(itineraries, list):
            continue
        for item in itineraries:
            if not isinstance(item, dict):
                continue
            raw_segments = item.get("flights")
            if not isinstance(raw_segments, list) or not raw_segments:
                continue

            segments: list[NormalizedFlightSegment] = []
            for raw in raw_segments:
                if not isinstance(raw, dict):
                    continue
                departure = raw.get("departure_airport")
                arrival = raw.get("arrival_airport")
                if not isinstance(departure, dict) or not isinstance(arrival, dict):
                    continue
                departure_id = departure.get("id")
                arrival_id = arrival.get("id")
                if not isinstance(departure_id, str) or not isinstance(arrival_id, str):
                    continue
                duration = raw.get("duration")
                segments.append(NormalizedFlightSegment(
                    departure_airport=departure_id.upper(),
                    departure_airport_name=departure.get("name") if isinstance(departure.get("name"), str) else None,
                    departure_time=departure.get("time") if isinstance(departure.get("time"), str) else None,
                    arrival_airport=arrival_id.upper(),
                    arrival_airport_name=arrival.get("name") if isinstance(arrival.get("name"), str) else None,
                    arrival_time=arrival.get("time") if isinstance(arrival.get("time"), str) else None,
                    airline=raw.get("airline") if isinstance(raw.get("airline"), str) else None,
                    flight_number=raw.get("flight_number") if isinstance(raw.get("flight_number"), str) else None,
                    duration_minutes=duration if isinstance(duration, int) and duration >= 0 else None,
                ))
            if not segments:
                continue

            price = item.get("price")
            if not isinstance(price, (int, float)) or isinstance(price, bool) or price <= 0:
                continue
            token = item.get("booking_token")
            if isinstance(token, str) and token in seen_tokens:
                continue
            if isinstance(token, str):
                seen_tokens.add(token)

            total_duration = item.get("total_duration")
            airlines = list(dict.fromkeys(
                segment.airline for segment in segments if segment.airline
            ))
            normalized.append(NormalizedFlight(
                price=float(price),
                currency=currency.upper(),
                trip_type=item.get("type") if isinstance(item.get("type"), str) else None,
                total_duration_minutes=total_duration if isinstance(total_duration, int) and total_duration >= 0 else None,
                stops=len(item.get("layovers", [])) if isinstance(item.get("layovers"), list) else 0,
                departure_airport=segments[0].departure_airport,
                arrival_airport=segments[-1].arrival_airport,
                departure_time=segments[0].departure_time,
                arrival_time=segments[-1].arrival_time,
                airlines=airlines,
                segments=segments,
                booking_token=token if isinstance(token, str) else None,
            ))
    return normalized
