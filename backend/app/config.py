"""Uygulama ayarları. Gizli değerler kodda değil, backend/.env dosyasında durur."""

import os
from pathlib import Path

from dotenv import load_dotenv

# backend/ klasörü (bu dosya backend/app/config.py içinde)
BACKEND_DIR = Path(__file__).resolve().parent.parent

# .env dosyasındaki satırları ortam değişkeni olarak yükler (dosya yoksa sessizce geçer)
load_dotenv(BACKEND_DIR / ".env")

ADMIN_KEY: str | None = os.getenv("ADMIN_KEY")

# Giriş token'larını (JWT) imzalayan gizli anahtar. Bilen herkes sahte token üretebilir: asla paylaşma.
JWT_SECRET: str | None = os.getenv("JWT_SECRET")
ACCESS_TOKEN_DAYS = 7

# Organizatörlerin yüklediği fotoğrafların klasörü (git'e girmez)
UPLOAD_DIR: Path = Path(os.getenv("UPLOAD_DIR", BACKEND_DIR / "uploads"))

# Varsayılan: backend/neyapsam.db. Testlerde başka bir dosya vermek için ortam değişkeni kullanılabilir.
DATABASE_URL: str = os.getenv("DATABASE_URL", f"sqlite:///{BACKEND_DIR / 'neyapsam.db'}")
