"""Admin yetkisi: anahtar ya da admin hesabı; yer fotoğrafı yükleme."""

from io import BytesIO

from PIL import Image
from sqlmodel import select

from app.config import UPLOAD_DIR
from app.models import Place, PlaceCategory, User
from tests.conftest import ADMIN_HEADERS, register_user


def _png() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (400, 300), (80, 160, 220)).save(buffer, "PNG")
    return buffer.getvalue()


def _make_admin(session, email):
    user = session.exec(select(User).where(User.email == email)).one()
    user.is_admin = True
    session.add(user)
    session.commit()


def _place(session) -> int:
    place = Place(
        name="Kafe", category=PlaceCategory.cafe, latitude=37.2, longitude=28.3,
        image_url="https://upload.wikimedia.org/x.jpg", image_attribution="Fotoğraf: X",
    )
    session.add(place)
    session.commit()
    return place.id


def test_admin_account_can_use_admin_endpoints(client, session):
    _, normal = register_user(client, email="normal@example.com")
    _, admin = register_user(client, email="admin@example.com")
    _make_admin(session, "admin@example.com")

    assert client.get("/admin/events", headers=normal).status_code == 403
    assert client.get("/admin/events", headers=admin).status_code == 200
    assert client.get("/admin/events", headers=ADMIN_HEADERS).status_code == 200
    assert client.get("/admin/events").status_code == 401
    assert client.get("/admin/events", headers={"Authorization": "Bearer bozuk"}).status_code == 401
    assert client.get("/auth/me", headers=admin).json()["is_admin"] is True


def test_is_admin_cannot_be_set_by_users(client):
    response = client.post("/auth/register", json={
        "email": "sinsi@example.com", "password": "gizli1234", "display_name": "Sinsi", "is_admin": True,
    })
    assert response.status_code == 201
    assert response.json()["user"]["is_admin"] is False


def test_place_photo_upload_and_remove(client, session):
    place_id = _place(session)
    _, normal = register_user(client, email="normal@example.com")
    url = f"/admin/places/{place_id}/image"
    files = {"file": ("foto.png", _png(), "image/png")}

    assert client.post(url, files=files, headers=normal).status_code == 403

    uploaded = client.post(url, files=files, headers=ADMIN_HEADERS)
    assert uploaded.status_code == 200
    body = uploaded.json()
    assert body["image_url"].startswith("/uploads/places/")
    assert body["image_attribution"] is None  # kendi fotoğrafın: atıf gerekmez
    saved = UPLOAD_DIR / "places" / body["image_url"].rsplit("/", 1)[1]
    assert saved.exists()
    assert client.get(body["image_url"]).status_code == 200

    # Yenisi yüklenince eskisi silinir
    second = client.post(url, files={"file": ("b.png", _png(), "image/png")}, headers=ADMIN_HEADERS).json()
    assert not saved.exists()

    assert client.request("DELETE", url, headers=ADMIN_HEADERS).status_code == 204
    assert not (UPLOAD_DIR / "places" / second["image_url"].rsplit("/", 1)[1]).exists()
    assert client.get(f"/places/{place_id}").json()["image_url"] is None

    assert client.post("/admin/places/999/image", files=files, headers=ADMIN_HEADERS).status_code == 404
