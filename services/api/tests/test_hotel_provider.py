from datetime import date

from app import hotel_provider


def test_amadeus_hotel_search_normalizes_lowest_offer(monkeypatch):
    monkeypatch.setenv("AMADEUS_API_KEY", "key")
    monkeypatch.setenv("AMADEUS_API_SECRET", "secret")
    calls = []

    def fake_request(url, *, headers=None, data=None):
        calls.append(url)
        if data is not None:
            return {"access_token": "token"}
        if "/by-city" in url:
            return {"data": [{"hotelId": "H1"}, {"hotelId": "H2"}]}
        return {
            "data": [
                {"hotel": {"name": "Hotel One"}, "offers": [
                    {"price": {"total": "250.00"}},
                    {"price": {"total": "199.50"}},
                ]},
                {"hotel": {"name": "Hotel Two"}, "offers": [
                    {"price": {"total": "0"}},
                    {"price": {"total": "invalid"}},
                ]},
            ]
        }

    monkeypatch.setattr(hotel_provider, "_request_json", fake_request)
    quotes = hotel_provider.search_amadeus_hotels(
        city_code="TYO", check_in=date(2027, 4, 1), check_out=date(2027, 4, 5)
    )

    assert len(quotes) == 1
    assert quotes[0].name == "Hotel One"
    assert quotes[0].price == 199.5
    assert quotes[0].currency == "USD"
    assert len(calls) == 3


def test_amadeus_hotel_search_requires_credentials(monkeypatch):
    monkeypatch.delenv("AMADEUS_API_KEY", raising=False)
    monkeypatch.delenv("AMADEUS_API_SECRET", raising=False)
    try:
        hotel_provider.search_amadeus_hotels(
            city_code="TYO", check_in=date(2027, 4, 1), check_out=date(2027, 4, 5)
        )
    except hotel_provider.HotelProviderError as exc:
        assert "requires AMADEUS_API_KEY" in str(exc)
    else:
        raise AssertionError("Expected missing-credentials error")
