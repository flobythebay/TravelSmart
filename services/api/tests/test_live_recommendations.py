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
