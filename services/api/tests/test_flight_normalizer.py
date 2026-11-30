from app.flight_normalizer import normalize_serpapi_flights


def test_normalizes_provider_itineraries_to_travelsmart_shape():
    payload = {
        "best_flights": [{
            "price": 525,
            "type": "Round trip",
            "total_duration": 910,
            "booking_token": "token-1",
            "flights": [
                {
                    "departure_airport": {"id": "sea", "name": "Seattle", "time": "2027-04-01 08:00"},
                    "arrival_airport": {"id": "nrt", "name": "Narita", "time": "2027-04-02 11:00"},
                    "duration": 660,
                    "airline": "Example Air",
                    "flight_number": "EA 10",
                },
                {
                    "departure_airport": {"id": "nrt", "name": "Narita", "time": "2027-04-12 14:00"},
                    "arrival_airport": {"id": "sea", "name": "Seattle", "time": "2027-04-12 07:00"},
                    "duration": 550,
                    "airline": "Example Air",
                    "flight_number": "EA 11",
                },
            ],
        }],
        "other_flights": [{
            "price": 600,
            "flights": [{
                "departure_airport": {"id": "sea"},
                "arrival_airport": {"id": "nrt"},
                "airline": "Other Air",
            }],
        }],
    }

    flights = normalize_serpapi_flights(payload, currency="usd")

    assert len(flights) == 2
    first = flights[0]
    assert first.price == 525
    assert first.currency == "USD"
    assert first.stops == 0
    assert first.departure_airport == "SEA"
    assert first.arrival_airport == "SEA"
    assert first.departure_time == "2027-04-01 08:00"
    assert first.arrival_time == "2027-04-12 07:00"
    assert first.airlines == ["Example Air"]
    assert first.segments[0].flight_number == "EA 10"
    assert first.booking_token == "token-1"
    assert flights[1].booking_token is None


def test_skips_malformed_or_unpriced_itineraries_and_deduplicates_tokens():
    itinerary = {
        "price": 300,
        "booking_token": "same-token",
        "flights": [{
            "departure_airport": {"id": "SFO"},
            "arrival_airport": {"id": "LAX"},
        }],
    }
    payload = {
        "best_flights": [itinerary, {"price": 0, "flights": itinerary["flights"]}],
        "other_flights": [itinerary, {"price": 400, "flights": []}],
    }

    flights = normalize_serpapi_flights(payload)

    assert len(flights) == 1
    assert flights[0].price == 300
