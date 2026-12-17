"""Şifre özetleme, JWT token üretme/doğrulama ve "giriş yapmış kullanıcı" bağımlılıkları."""

from datetime import timedelta
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from sqlmodel import Session

from app import config
from app.database import get_session
from app.models import User, UserRole, utcnow

# Argon2id: şu an önerilen şifre özetleme algoritması. Bilerek yavaş ve bellek yoğun;
# böylece çalınan bir veritabanındaki şifreleri deneme-yanılmayla kırmak çok pahalı olur.
_hasher = PasswordHash.recommended()
# Kullanıcı bulunamadığında da bir doğrulama yapıp süreyi eşitlemek için (aşağıya bak)
_DUMMY_HASH = _hasher.hash("zamanlama-esitleme-icin-sahte-sifre")

JWT_ALGORITHM = "HS256"
JWT_ISSUER = "neyapsam"


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    """Kullanıcı yoksa da sahte bir özetle doğrulama yapar: cevap süresinden
    'bu e-posta kayıtlı mı' bilgisi sızmasın (timing attack)."""
    if password_hash is None:
        _hasher.verify(password, _DUMMY_HASH)
        return False
    return _hasher.verify(password, password_hash)


def jwt_secret() -> str:
    if not config.JWT_SECRET or len(config.JWT_SECRET) < 32:
        raise RuntimeError("JWT_SECRET ayarlı değil ya da çok kısa (en az 32 karakter). backend/.env'i kontrol et.")
    return config.JWT_SECRET


def create_access_token(user: User) -> str:
    now = utcnow()
    payload = {
        "sub": str(user.id),          # kimin token'ı
        "ver": user.token_version,    # eşleşmezse token iptal edilmiş demektir
        "iss": JWT_ISSUER,
        "iat": now,
        "exp": now + timedelta(days=config.ACCESS_TOKEN_DAYS),
    }
    return jwt.encode(payload, jwt_secret(), algorithm=JWT_ALGORITHM)


_UNAUTHORIZED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Oturumun geçersiz ya da süresi dolmuş, lütfen tekrar giriş yap.",
    headers={"WWW-Authenticate": "Bearer"},
)

# auto_error=False: header hiç yoksa kendi Türkçe mesajımızı verelim
_bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    session: Annotated[Session, Depends(get_session)],
) -> User:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bu işlem için giriş yapman gerekiyor.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = jwt.decode(
            credentials.credentials,
            jwt_secret(),
            algorithms=[JWT_ALGORITHM],  # algoritmayı sabitlemek "alg: none" saldırısını engeller
            issuer=JWT_ISSUER,
            options={"require": ["exp", "iat", "sub", "iss"]},
        )
        user_id = int(payload["sub"])
        version = int(payload.get("ver", -1))
    except (jwt.InvalidTokenError, ValueError, KeyError):
        raise _UNAUTHORIZED

    user = session.get(User, user_id)
    if user is None or user.token_version != version:
        raise _UNAUTHORIZED  # hesap silinmiş ya da token iptal edilmiş
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_organizer(user: CurrentUser) -> User:
    if user.role != UserRole.organizer:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Bu işlem sadece organizatör hesapları için.",
        )
    return user


CurrentOrganizer = Annotated[User, Depends(require_organizer)]
