"""Admin anahtarı kontrolü."""

import secrets

from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader

from app.config import ADMIN_KEY

# APIKeyHeader sayesinde /docs sayfasında "Authorize" butonu çıkar, anahtarı oraya bir kez girersin.
admin_key_header = APIKeyHeader(name="X-Admin-Key", auto_error=False)


def require_admin(key: str | None = Security(admin_key_header)) -> None:
    if not ADMIN_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Sunucuda ADMIN_KEY ayarlı değil. backend/.env dosyasını kontrol et.",
        )
    if key is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bu işlem için X-Admin-Key header'ı gerekli.",
        )
    # compare_digest, karşılaştırma süresinden anahtarın tahmin edilmesini (timing attack) engeller
    if not secrets.compare_digest(key, ADMIN_KEY):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin anahtarı hatalı.",
        )
