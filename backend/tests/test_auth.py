"""Kayıt, giriş ve oturum güvenliği testleri."""

from datetime import timedelta

import jwt
from sqlmodel import select

from app import config
from app.auth import JWT_ALGORITHM, JWT_ISSUER
from app.models import User, utcnow
from tests.conftest import register_user


def test_register_returns_token_and_user(client):
    token, headers = register_user(client, email="  Ayse@Example.com ", role="organizer")
    me = client.get("/auth/me", headers=headers)
    assert me.status_code == 200
    body = me.json()
    assert body["email"] == "ayse@example.com"  # küçük harfe çevrildi, boşluklar atıldı
    assert body["role"] == "organizer"
    assert "password_hash" not in body and "token_version" not in body


def test_password_is_stored_hashed(client, session):
    register_user(client, password="gizli1234")
    user = session.exec(select(User)).one()
    assert "gizli1234" not in user.password_hash
    assert user.password_hash.startswith("$argon2id$")


def test_duplicate_email_is_rejected(client):
    register_user(client, email="ayse@example.com")
    response = client.post(
        "/auth/register",
        json={"email": "AYSE@example.com", "password": "baska1234", "display_name": "Başka"},
    )
    assert response.status_code == 409


def test_weak_or_invalid_registration_is_rejected(client):
    cases = [
        {"email": "gecersiz", "password": "gizli1234", "display_name": "A"},       # e-posta değil
        {"email": "a@example.com", "password": "kisa1", "display_name": "A"},      # 8'den kısa
        {"email": "a@example.com", "password": "12345678", "display_name": "A"},   # sadece rakam
        {"email": "a@example.com", "password": "gizli1234", "display_name": "  "}, # boş isim
        {"email": "a@example.com", "password": "gizli1234", "display_name": "A", "role": "admin"},  # olmayan rol
    ]
    for body in cases:
        assert client.post("/auth/register", json=body).status_code == 422, body


def test_login_success_and_generic_failure_message(client):
    register_user(client, email="ayse@example.com", password="gizli1234")

    ok = client.post("/auth/login", json={"email": "AYSE@example.com", "password": "gizli1234"})
    assert ok.status_code == 200
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {ok.json()['access_token']}"}).status_code == 200

    wrong_password = client.post("/auth/login", json={"email": "ayse@example.com", "password": "yanlis123"})
    unknown_email = client.post("/auth/login", json={"email": "yok@example.com", "password": "gizli1234"})
    # İkisi de aynı cevabı vermeli: hangi e-postanın kayıtlı olduğu anlaşılmasın
    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()


def test_too_many_failed_logins_are_blocked(client):
    register_user(client, email="ayse@example.com", password="gizli1234")
    for _ in range(5):
        client.post("/auth/login", json={"email": "ayse@example.com", "password": "yanlis123"})
    # Doğru şifreyle bile 6. deneme engellenir
    blocked = client.post("/auth/login", json={"email": "ayse@example.com", "password": "gizli1234"})
    assert blocked.status_code == 429


def test_requests_without_valid_token_are_rejected(client):
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer bozuk.token.degeri"}).status_code == 401


def _forge(payload: dict, secret: str = None) -> dict:
    token = jwt.encode(payload, secret or config.JWT_SECRET, algorithm=JWT_ALGORITHM)
    return {"Authorization": f"Bearer {token}"}


def test_forged_and_expired_tokens_are_rejected(client):
    register_user(client)
    now = utcnow()
    base = {"sub": "1", "ver": 0, "iss": JWT_ISSUER, "iat": now, "exp": now + timedelta(hours=1)}

    assert client.get("/auth/me", headers=_forge(base)).status_code == 200  # kontrol: geçerli token
    # Başka bir anahtarla imzalanmış (sahte) token
    assert client.get("/auth/me", headers=_forge(base, "baska-bir-gizli-anahtar-en-az-32-karakter")).status_code == 401
    # Süresi dolmuş token
    expired = {**base, "iat": now - timedelta(days=8), "exp": now - timedelta(days=1)}
    assert client.get("/auth/me", headers=_forge(expired)).status_code == 401
    # İmzasız ("alg: none") token
    unsigned = jwt.encode(base, None, algorithm="none")
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {unsigned}"}).status_code == 401


def test_logout_all_invalidates_old_tokens(client):
    _, headers = register_user(client)
    assert client.post("/auth/logout-all", headers=headers).status_code == 204
    assert client.get("/auth/me", headers=headers).status_code == 401


def test_delete_account_requires_password(client, session):
    _, headers = register_user(client, password="gizli1234")
    wrong = client.request("DELETE", "/auth/me", json={"password": "yanlis123"}, headers=headers)
    assert wrong.status_code == 403
    ok = client.request("DELETE", "/auth/me", json={"password": "gizli1234"}, headers=headers)
    assert ok.status_code == 204
    assert session.exec(select(User)).first() is None
    assert client.get("/auth/me", headers=headers).status_code == 401  # silinen hesabın token'ı da çalışmaz
