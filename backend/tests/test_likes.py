"""Sunucudaki beğeniler."""

from datetime import timedelta

from app.models import Event, EventCategory, EventStatus, Place, PlaceCategory, utcnow
from tests.conftest import register_user


def _place(session, name="Kafe"):
    place = Place(name=name, category=PlaceCategory.cafe, latitude=37.2, longitude=28.3)
    session.add(place)
    session.commit()
    return place.id


def _event(session, status=EventStatus.approved):
    event = Event(
        title="Konser", category=EventCategory.music, venue_name="Park", latitude=37.2, longitude=28.3,
        starts_at=utcnow() + timedelta(days=1), status=status,
    )
    session.add(event)
    session.commit()
    return event.id


def test_like_list_unlike(client, session):
    _, headers = register_user(client)
    place_id, event_id = _place(session), _event(session)

    assert client.put(f"/me/likes/place/{place_id}", headers=headers).status_code == 204
    assert client.put(f"/me/likes/event/{event_id}", headers=headers).status_code == 204
    assert client.put(f"/me/likes/place/{place_id}", headers=headers).status_code == 204  # tekrar: sorun yok

    likes = client.get("/me/likes", headers=headers).json()
    assert [(l["kind"], (l["place"] or l["event"])["id"]) for l in likes] == [
        ("event", event_id),  # en yeni önce
        ("place", place_id),
    ]

    assert client.delete(f"/me/likes/place/{place_id}", headers=headers).status_code == 204
    assert [l["kind"] for l in client.get("/me/likes", headers=headers).json()] == ["event"]


def test_likes_are_private_per_user(client, session):
    _, ayse = register_user(client, email="ayse@example.com")
    _, mehmet = register_user(client, email="mehmet@example.com")
    client.put(f"/me/likes/place/{_place(session)}", headers=ayse)
    assert client.get("/me/likes", headers=mehmet).json() == []
    assert client.get("/me/likes").status_code == 401


def test_cannot_like_missing_or_unapproved_items(client, session):
    _, headers = register_user(client)
    assert client.put("/me/likes/place/999", headers=headers).status_code == 404
    pending = _event(session, status=EventStatus.pending)
    assert client.put(f"/me/likes/event/{pending}", headers=headers).status_code == 404
    assert client.put("/me/likes/kafe/1", headers=headers).status_code == 422
