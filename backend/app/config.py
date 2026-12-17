"""Uygulama ayarları. Gizli değerler kodda değil, backend/.env dosyasında durur."""

import os
from pathlib import Path

from dotenv import load_dotenv

# backend/ klasörü (bu dosya backend/app/config.py içinde)
BACKEND_DIR = Path(__file__).resolve().parent.parent

# .env dosyasındaki satırları ortam değişkeni olarak yükler (dosya yoksa sessizce geçer)
load_dotenv(BACKEND_DIR / ".env")

ADMIN_KEY: str | None = os.getenv("ADMIN_KEY")

# Varsayılan: backend/neyapsam.db. Testlerde başka bir dosya vermek için ortam değişkeni kullanılabilir.
DATABASE_URL: str = os.getenv("DATABASE_URL", f"sqlite:///{BACKEND_DIR / 'neyapsam.db'}")
