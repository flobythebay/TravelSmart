"""Amadeus hotel-offer search adapter.

Requires an Amadeus Self-Service test or production API key/secret.
Prices are provider quotes, not guaranteed final booking prices.
"""
import os
from datetime import date
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from app.pricing import HotelQuote


class HotelProviderError(RuntimeError):
    pass


def _request_json(url: str, *, headers: dict[str, str] | None = None, data: bytes | None = None) -> dict:
    request = Request(url, headers=headers or {}, data=data, method="POST" if data is not None else "GET")
    try:
        with urlopen(request, timeout=20) as response:
            import json
            return json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        raise HotelProviderError(f"Amadeus hotel search request failed: {exc}") from exc


def search_amadeus_hotels(
    *, city_code: str, check_in: date, check_out: date, adults: int = 1, currency: str = "USD"
) -> list[HotelQuote]:
    """Search hotel offers for an IATA city code and normalize the lowest offer per hotel."""
    key = os.getenv("AMADEUS_API_KEY")
    secret = os.getenv("AMADEUS_API_SECRET")
    if not key or not secret:
        raise HotelProviderError("Live hotel search requires AMADEUS_API_KEY and AMADEUS_API_SECRET.")
    if check_out <= check_in:
        raise HotelProviderError("Hotel check-out must be after check-in.")

    base = os.getenv("AMADEUS_API_BASE_URL", "https://test.api.amadeus.com").rstrip("/")
    token_payload = _request_json(
        f"{base}/v1/security/oauth2/token",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        data=urlencode({"grant_type": "client_credentials", "client_id": key, "client_secret": secret}).encode(),
    )
    token = token_payload.get("access_token")
    if not token:
        raise HotelProviderError("Amadeus authentication response did not include an access token.")

    hotels_payload = _request_json(
        f"{base}/v1/reference-data/locations/hotels/by-city?{urlencode({'cityCode': city_code.upper()})}",
        headers={"Authorization": f"Bearer {token}"},
    )
    hotel_ids = [item.get("hotelId") for item in hotels_payload.get("data", []) if item.get("hotelId")]
    quotes: list[HotelQuote] = []
    # Amadeus hotel-offers accepts a bounded hotel-id list; query chunks to avoid oversized requests.
    for offset in range(0, min(len(hotel_ids), 100), 20):
        params = {
            "hotelIds": ",".join(hotel_ids[offset:offset + 20]),
            "checkInDate": check_in.isoformat(),
            "checkOutDate": check_out.isoformat(),
            "adults": adults,
            "currency": currency.upper(),
        }
        payload = _request_json(
            f"{base}/v3/shopping/hotel-offers?{urlencode(params)}",
            headers={"Authorization": f"Bearer {token}"},
        )
        for item in payload.get("data", []):
            hotel = item.get("hotel") or {}
            offers = item.get("offers") or []
            prices = []
            for offer in offers:
                price = (offer.get("price") or {}).get("total")
                try:
                    amount = float(price)
                except (TypeError, ValueError):
                    continue
                if amount > 0:
                    prices.append(amount)
            if prices:
                quotes.append(HotelQuote(
                    check_in=check_in,
                    check_out=check_out,
                    name=hotel.get("name") or hotel.get("hotelId") or "Hotel",
                    price=min(prices),
                    currency=currency.upper(),
                ))
    return quotes
