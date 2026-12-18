"""Admin yetkisi kontrolü.

İki yol var:
  1. X-Admin-Key header'ı (bilgisayardan, /docs sayfası ya da requests.http ile)
  2. is_admin işaretli bir hesapla giriş yapmak (telefondaki admin ekranları)
Anahtar telefona konmaz: uygulama paketinden çıkarılabilir. Telefonda hesap + şifre kullanılır.
"""

import secrets
from typing import Annotated

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials
from sqlmodel import Session

from app.auth import _bearer, get_current_user
from app.config import ADMIN_KEY
from app.database import get_session

# APIKeyHeader sayesinde /docs sayfasında "Authorize" butonu çıkar, anahtarı oraya bir kez girersin.
admin_key_header = APIKeyHeader(name="X-Admin-Key", auto_error=False)


def require_admin(
    session: Annotated[Session, Depends(get_session)],
    key: str | None = Security(admin_key_header),
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> None:
    if key is not None:
        if not ADMIN_KEY:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Sunucuda ADMIN_KEY ayarlı değil. backend/.env dosyasını kontrol et.",
            )
        # compare_digest, karşılaştırma süresinden anahtarın tahmin edilmesini (timing attack) engeller
        if not secrets.compare_digest(key, ADMIN_KEY):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin anahtarı hatalı.")
        return

    if credentials is not None:
        # Token'ı normal girişle aynı sıkılıkta doğrula (imza, süre, iptal)
        user = get_current_user(credentials, session)
        if not user.is_admin:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Bu işlem sadece adminler için.")
        return

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Bu işlem için X-Admin-Key header'ı ya da admin hesabıyla giriş gerekli.",
    )
