"""GET /recommendations uç noktasının testleri (geçici veritabanı + sahte hava durumu)."""

from datetime import timedelta

from app.models import Event, EventCategory, Place, PlaceCategory, utcnow
from app.services.weather import WeatherCondition, WeatherUnavailable

# Muğla merkezi
LAT, LON = 37.2153, 28.3636


def add_place(session, name, category, is_outdoor, lat=LAT + 0.005, lon=LON, **kwargs):
    place = Place(name=name, category=category, is_outdoor=is_outdoor, latitude=lat, longitude=lon, **kwargs)
    session.add(place)
    session.commit()
    return place


def add_event(session, title, starts_in: timedelta, ends_in: timedelta | None = None):
    now = utcnow()
    event = Event(
        title=title, category=EventCategory.quiz_night, venue_name="Kafe",
        latitude=LAT, longitude=LON, starts_at=now + starts_in,
        ends_at=now + ends_in if ends_in is not None else None,
    )
    session.add(event)
    session.commit()
    return event


def get(client, **params):
    return client.get("/recommendations", params={"lat": LAT, "lon": LON, **params})


def titles(response):
    return [item["title"] for item in response.json()["items"]]


def test_rain_puts_indoor_place_first(client, session, fake_weather):
    add_place(session, "Park", PlaceCategory.park, is_outdoor=True)
    add_place(session, "Kafe", PlaceCategory.cafe, is_outdoor=False)

    fake_weather(WeatherCondition.rain)
    rainy = get(client, likes="park,cafe")
    assert rainy.status_code == 200
    assert titles(rainy)[0] == "Kafe"
    assert rainy.json()["weather"]["condition"] == "rain"

    fake_weather(WeatherCondition.clear)
    sunny = get(client, likes="park,cafe", group="true")
    assert titles(sunny)[0] == "Park"


def test_every_item_has_reason_and_breakdown(client, session, fake_weather):
    fake_weather()
    add_place(session, "Müze", PlaceCategory.museum, is_outdoor=False)
    item = get(client, likes="museum").json()["items"][0]
    assert item["reason"].startswith("Müzeleri seviyorsun")
    assert item["score_breakdown"]["taste"] == 2.0
    assert item["kind"] == "place"


def test_only_upcoming_events_within_a_week(client, session, fake_weather):
    fake_weather()
    add_event(session, "Geçmiş", starts_in=timedelta(days=-2), ends_in=timedelta(days=-2, hours=3))
    add_event(session, "Devam eden", starts_in=timedelta(hours=-1), ends_in=timedelta(hours=2))
    add_event(session, "Bu akşam", starts_in=timedelta(hours=5))
    add_event(session, "Çok ileride", starts_in=timedelta(days=30))
    assert sorted(titles(get(client))) == ["Bu akşam", "Devam eden"]


def test_max_distance_filters_far_places(client, session, fake_weather):
    fake_weather()
    add_place(session, "Yakın", PlaceCategory.cafe, is_outdoor=False)
    add_place(session, "Uzak", PlaceCategory.cafe, is_outdoor=False, lat=LAT + 0.5)  # ~55 km
    assert titles(get(client, max_distance_km=10)) == ["Yakın"]


def test_unknown_like_category_is_rejected(client, fake_weather):
    fake_weather()
    response = get(client, likes="cafe,kafe")
    assert response.status_code == 422
    assert "kafe" in response.json()["detail"]


def test_works_without_weather_service(client, session, monkeypatch):
    def broken(lat, lon):
        raise WeatherUnavailable("kapalı")

    monkeypatch.setattr("app.routers.recommendations.get_weather", broken)
    add_place(session, "Kafe", PlaceCategory.cafe, is_outdoor=False)
    response = get(client)
    assert response.status_code == 200
    assert response.json()["weather"] is None
    assert titles(response) == ["Kafe"]
