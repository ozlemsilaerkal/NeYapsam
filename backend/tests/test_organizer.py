"""Organizatör etkinlikleri, admin onayı ve fotoğraf yükleme testleri."""

from datetime import timedelta
from io import BytesIO

from PIL import Image
from sqlmodel import select

from app.images import EVENTS_DIR
from app.models import Event, Like, utcnow
from tests.conftest import ADMIN_HEADERS, register_user


def event_body(**overrides):
    body = {
        "title": "Quiz Night",
        "category": "quiz_night",
        "venue_name": "Kafe",
        "latitude": 37.2153,
        "longitude": 28.3636,
        "starts_at": (utcnow() + timedelta(days=2)).isoformat(),
    }
    body.update(overrides)
    return body


def public_titles(client):
    return [e["title"] for e in client.get("/events").json()]


def test_organizer_event_needs_admin_approval(client):
    _, org = register_user(client, email="org@example.com", role="organizer")
    created = client.post("/organizer/events", json=event_body(), headers=org)
    assert created.status_code == 201
    event_id = created.json()["id"]
    assert created.json()["status"] == "pending"

    # Onaylanmadan herkese açık listede ve detayda görünmez
    assert public_titles(client) == []
    assert client.get(f"/events/{event_id}").status_code == 404

    # Admin bekleyenleri görür ve onaylar
    pending = client.get("/admin/events", headers=ADMIN_HEADERS).json()
    assert [e["id"] for e in pending] == [event_id]
    assert client.post(f"/admin/events/{event_id}/approve", headers=ADMIN_HEADERS).status_code == 200
    assert public_titles(client) == ["Quiz Night"]


def test_editing_approved_event_sends_it_back_to_review(client):
    _, org = register_user(client, email="org@example.com", role="organizer")
    event_id = client.post("/organizer/events", json=event_body(), headers=org).json()["id"]
    client.post(f"/admin/events/{event_id}/approve", headers=ADMIN_HEADERS)

    edited = client.patch(f"/organizer/events/{event_id}", json={"title": "Değişti"}, headers=org)
    assert edited.json()["status"] == "pending"
    assert public_titles(client) == []


def test_rejection_reason_is_shown_to_organizer(client):
    _, org = register_user(client, email="org@example.com", role="organizer")
    event_id = client.post("/organizer/events", json=event_body(), headers=org).json()["id"]
    client.post(f"/admin/events/{event_id}/reject", json={"reason": "Tarih eksik"}, headers=ADMIN_HEADERS)
    mine = client.get("/organizer/events", headers=org).json()
    assert mine[0]["status"] == "rejected" and mine[0]["rejection_reason"] == "Tarih eksik"


def test_permissions(client):
    _, seeker = register_user(client, email="seeker@example.com", role="seeker")
    _, org_a = register_user(client, email="a@example.com", role="organizer")
    _, org_b = register_user(client, email="b@example.com", role="organizer")
    event_id = client.post("/organizer/events", json=event_body(), headers=org_a).json()["id"]

    assert client.post("/organizer/events", json=event_body(), headers=seeker).status_code == 403
    assert client.post("/organizer/events", json=event_body()).status_code == 401
    # Başka organizatörün etkinliği: varlığı bile sızmasın diye 404
    assert client.patch(f"/organizer/events/{event_id}", json={"title": "X"}, headers=org_b).status_code == 404
    assert client.delete(f"/organizer/events/{event_id}", headers=org_b).status_code == 404
    assert client.get("/organizer/events", headers=org_b).json() == []
    # Admin uç noktaları anahtarsız çalışmaz
    assert client.get("/admin/events").status_code == 401


def test_organizer_cannot_set_image_url_or_dangerous_links(client):
    _, org = register_user(client, email="org@example.com", role="organizer")
    created = client.post(
        "/organizer/events", json=event_body(image_url="https://kotu.example.com/x.jpg"), headers=org
    )
    assert created.json()["image_url"] is None  # sadece yükleme ile eklenebilir
    bad_link = client.post("/organizer/events", json=event_body(source_url="javascript:alert(1)"), headers=org)
    assert bad_link.status_code == 422


def _image_bytes(fmt="JPEG", size=(800, 600), exif_gps=False) -> bytes:
    img = Image.new("RGB", size, (255, 120, 80))
    buffer = BytesIO()
    kwargs = {}
    if exif_gps:
        exif = Image.Exif()
        exif[0x8825] = {1: "N", 2: (37.0, 12.0, 55.0)}  # GPS bilgisi
        kwargs["exif"] = exif
    img.save(buffer, fmt, **kwargs)
    return buffer.getvalue()


def test_image_upload_is_validated_and_stripped(client):
    _, org = register_user(client, email="org@example.com", role="organizer")
    event_id = client.post("/organizer/events", json=event_body(), headers=org).json()["id"]
    client.post(f"/admin/events/{event_id}/approve", headers=ADMIN_HEADERS)

    upload = client.post(
        f"/organizer/events/{event_id}/image",
        files={"file": ("foto.jpg", _image_bytes(exif_gps=True, size=(4000, 3000)), "image/jpeg")},
        headers=org,
    )
    assert upload.status_code == 200
    body = upload.json()
    assert body["image_url"].startswith("/uploads/events/") and body["image_url"].endswith(".jpg")
    assert body["status"] == "pending"  # yeni fotoğraf da onaydan geçmeli

    saved = Image.open(EVENTS_DIR / body["image_url"].rsplit("/", 1)[1])
    assert max(saved.size) == 1600            # küçültüldü
    assert 0x8825 not in saved.getexif()      # GPS bilgisi silindi

    # Sunucudan indirilebiliyor
    assert client.get(body["image_url"]).status_code == 200


def test_image_upload_rejects_bad_files(client):
    _, org = register_user(client, email="org@example.com", role="organizer")
    event_id = client.post("/organizer/events", json=event_body(), headers=org).json()["id"]
    url = f"/organizer/events/{event_id}/image"

    fake = client.post(url, files={"file": ("foto.jpg", b"<script>alert(1)</script>", "image/jpeg")}, headers=org)
    assert fake.status_code == 415
    gif = client.post(url, files={"file": ("a.gif", _image_bytes("GIF"), "image/gif")}, headers=org)
    assert gif.status_code == 415
    huge = client.post(url, files={"file": ("b.jpg", b"0" * (5 * 1024 * 1024 + 1), "image/jpeg")}, headers=org)
    assert huge.status_code == 413


def test_replacing_or_deleting_removes_old_file(client):
    _, org = register_user(client, email="org@example.com", role="organizer")
    event_id = client.post("/organizer/events", json=event_body(), headers=org).json()["id"]
    url = f"/organizer/events/{event_id}/image"
    first = client.post(url, files={"file": ("a.png", _image_bytes("PNG"), "image/png")}, headers=org).json()
    second = client.post(url, files={"file": ("b.png", _image_bytes("PNG"), "image/png")}, headers=org).json()
    first_file = EVENTS_DIR / first["image_url"].rsplit("/", 1)[1]
    second_file = EVENTS_DIR / second["image_url"].rsplit("/", 1)[1]
    assert not first_file.exists() and second_file.exists()

    client.delete(f"/organizer/events/{event_id}", headers=org)
    assert not second_file.exists()


def test_deleting_organizer_account_removes_their_events_and_likes(client, session):
    _, org = register_user(client, email="org@example.com", role="organizer", password="gizli1234")
    event_id = client.post("/organizer/events", json=event_body(), headers=org).json()["id"]
    client.post(f"/admin/events/{event_id}/approve", headers=ADMIN_HEADERS)
    client.put(f"/me/likes/event/{event_id}", headers=org)

    client.request("DELETE", "/auth/me", json={"password": "gizli1234"}, headers=org)
    session.expire_all()
    assert session.exec(select(Event)).first() is None
    assert session.exec(select(Like)).first() is None


def test_past_events_and_pending_limit(client, monkeypatch):
    import app.routers.organizer as organizer_router

    _, org = register_user(client, email="org@example.com", role="organizer")
    past = (utcnow() - timedelta(hours=1)).isoformat()
    assert client.post("/organizer/events", json=event_body(starts_at=past), headers=org).status_code == 422
    bad_end = event_body(ends_at=utcnow().isoformat())  # başlangıçtan önce bitiyor
    assert client.post("/organizer/events", json=bad_end, headers=org).status_code == 422

    monkeypatch.setattr(organizer_router, "MAX_PENDING", 2)
    assert client.post("/organizer/events", json=event_body(), headers=org).status_code == 201
    assert client.post("/organizer/events", json=event_body(), headers=org).status_code == 201
    assert client.post("/organizer/events", json=event_body(), headers=org).status_code == 429
