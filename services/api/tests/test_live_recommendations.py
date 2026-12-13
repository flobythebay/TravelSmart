from app import main
from app.pricing import HotelQuote


def test_live_recommendations_combines_flight_and_matching_hotel(monkeypatch):
    monkeypatch.setattr(main, "search_google_flights", lambda **kwargs: {
        "best_flights": [{
            "price": 500,
            "flights": [
                {
                    "departure_airport": {"id": "SEA", "time": "2027-04-01 08:00"},
                    "arrival_airport": {"id": "HND", "time": "2027-04-02 11:00"},
                    "airline": "Example Air",
                },
                {
                    "departure_airport": {"id": "KIX", "time": "2027-04-10 14:00"},
                    "arrival_airport": {"id": "SEA", "time": "2027-04-10 07:00"},
                    "airline": "Example Air",
                },
            ],
        }],
    })
    request = main.LiveFlightHotelSearchRequest(
        departure_id="SEA",
        arrival_id="HND",
        outbound_date="2027-04-01",
        return_date="2027-04-10",
        destination="Japan",
        destination_country="Japan",
        origin_country="United States",
        hotel_quotes=[
            HotelQuote(check_in="2027-04-01", check_out="2027-04-10",
                       name="Japan hotel", price=700, currency="USD"),
            HotelQuote(check_in="2027-04-02", check_out="2027-04-10",
                       name="Wrong dates", price=100, currency="USD"),
        ],
    )

    result = main.recommend_live_flight_hotel_options(request)

    assert len(result.recommendations) == 1
    assert result.recommendations[0].total_price == 1200
    assert result.recommendations[0].hotel_name == "Japan hotel"
    assert result.recommendations[0].arrival_airport == "HND"
    assert result.recommendations[0].return_departure_airport == "KIX"


def test_live_recommendations_returns_empty_when_provider_has_no_round_trips(monkeypatch):
    monkeypatch.setattr(main, "search_google_flights", lambda **kwargs: {
        "best_flights": [{
            "price": 200,
            "flights": [{
                "departure_airport": {"id": "SEA"},
                "arrival_airport": {"id": "SFO"},
            }],
        }],
    })
    request = main.LiveFlightHotelSearchRequest(
        departure_id="SEA",
        arrival_id="SFO",
        outbound_date="2027-04-01",
        return_date="2027-04-10",
        destination="California",
        destination_country="United States",
        origin_country="United States",
        hotel_quotes=[
            HotelQuote(check_in="2027-04-01", check_out="2027-04-10",
                       name="Hotel", price=300, currency="USD"),
        ],
    )

    result = main.recommend_live_flight_hotel_options(request)

    assert result.recommendations == []
    assert "No usable round-trip" in result.price_data_note


def test_live_recommendations_fetches_hotel_quotes_when_city_code_is_given(monkeypatch):
    monkeypatch.setattr(main, "search_google_flights", lambda **kwargs: {
        "best_flights": [{
            "price": 500,
            "flights": [
                {
                    "departure_airport": {"id": "SEA", "time": "2027-04-01 08:00"},
                    "arrival_airport": {"id": "HND", "time": "2027-04-01 11:00"},
                },
                {
                    "departure_airport": {"id": "KIX", "time": "2027-04-10 14:00"},
                    "arrival_airport": {"id": "SEA", "time": "2027-04-10 07:00"},
                },
            ],
        }],
    })
    hotel_calls = []
    def fake_hotels(**kwargs):
        hotel_calls.append(kwargs)
        return [HotelQuote(
            check_in="2027-04-01", check_out="2027-04-10",
            name="Live hotel", price=650, currency="USD",
        )]
    monkeypatch.setattr(main, "search_amadeus_hotels", fake_hotels)

    request = main.LiveFlightHotelSearchRequest(
        departure_id="SEA", arrival_id="HND",
        outbound_date="2027-04-01", return_date="2027-04-10",
        destination="Japan", destination_country="Japan",
        origin_country="United States", hotel_city_code="TYO",
    )
    result = main.recommend_live_flight_hotel_options(request)

    assert len(result.recommendations) == 1
    assert result.recommendations[0].hotel_name == "Live hotel"
    assert result.recommendations[0].total_price == 1150
    assert hotel_calls == [{
        "city_code": "TYO",
        "check_in": request.outbound_date,
        "check_out": request.return_date,
        "adults": 1,
        "currency": "USD",
    }]


def test_live_recommendations_requires_hotel_quotes_or_city_code(monkeypatch):
    monkeypatch.setattr(main, "search_google_flights", lambda **kwargs: {"best_flights": []})
    request = main.LiveFlightHotelSearchRequest(
        departure_id="SEA", arrival_id="HND",
        outbound_date="2027-04-01", return_date="2027-04-10",
        destination="Japan", destination_country="Japan",
        origin_country="United States",
    )
    try:
        main.recommend_live_flight_hotel_options(request)
    except Exception as exc:
        assert "hotel_quotes or a hotel_city_code" in str(exc)
    else:
        raise AssertionError("Expected missing hotel search input to fail")



def test_live_recommendations_filters_excluded_airlines(monkeypatch):
    monkeypatch.setattr(main, "search_google_flights", lambda **kwargs: {
        "best_flights": [{
            "price": 450,
            "flights": [
                {
                    "departure_airport": {"id": "SEA", "time": "2027-04-01 08:00"},
                    "arrival_airport": {"id": "HND", "time": "2027-04-01 11:00"},
                    "airline": "Excluded Air",
                },
                {
                    "departure_airport": {"id": "HND", "time": "2027-04-10 14:00"},
                    "arrival_airport": {"id": "SEA", "time": "2027-04-10 07:00"},
                    "airline": "Excluded Air",
                },
            ],
        }],
    })
    request = main.LiveFlightHotelSearchRequest(
        departure_id="SEA", arrival_id="HND",
        outbound_date="2027-04-01", return_date="2027-04-10",
        destination="Japan", destination_country="Japan",
        origin_country="United States",
        excluded_airlines=[" excluded air "],
        hotel_quotes=[
            HotelQuote(check_in="2027-04-01", check_out="2027-04-10",
                       name="Japan hotel", price=700, currency="USD"),
        ],
    )

    result = main.recommend_live_flight_hotel_options(request)

    assert result.recommendations == []
    assert "No usable round-trip" in result.price_data_note



def test_live_search_rejects_malformed_airport_identifiers_and_currency():
    import pytest
    from pydantic import ValidationError

    valid = {
        "departure_id": "SEA",
        "arrival_id": "HND",
        "outbound_date": "2027-04-01",
        "return_date": "2027-04-10",
        "destination": "Japan",
        "destination_country": "Japan",
        "origin_country": "United States",
        "hotel_quotes": [
            HotelQuote(check_in="2027-04-01", check_out="2027-04-10",
                       name="Japan hotel", price=700, currency="USD"),
        ],
    }

    for field, value in [
        ("departure_id", "SEATTLE"),
        ("arrival_id", "H@D"),
        ("currency", "US"),
    ]:
        with pytest.raises(ValidationError):
            main.LiveFlightHotelSearchRequest(**{**valid, field: value})
