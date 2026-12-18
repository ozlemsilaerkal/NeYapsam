"""Yüklenen fotoğrafları güvenli biçimde işleyip kaydeder.

Kullanıcıdan gelen dosyaya güvenmiyoruz:
  - boyut sınırı (sunucuyu dev dosyalarla doldurmayı engeller)
  - Pillow ile açıp gerçekten resim mi diye bakıyoruz (uzantıya/başlığa güvenmeden)
  - "decompression bomb" koruması: küçük dosya ama devasa piksel sayısı
  - JPEG olarak yeniden kaydediyoruz: dosyaya gizlenmiş içerik ve EXIF (GPS konumu dahil) silinir
  - dosya adını sunucu üretir (rastgele): "../../" gibi adlarla başka yere yazılamaz
"""

import uuid
import warnings
from io import BytesIO
from typing import BinaryIO

from fastapi import HTTPException, status
from PIL import Image, ImageOps, UnidentifiedImageError

from app.config import UPLOAD_DIR

# Alt klasörler: organizatör afişleri ve adminin yüklediği yer fotoğrafları
FOLDERS = ("events", "places")
EVENTS_DIR = UPLOAD_DIR / "events"
EVENTS_URL_PREFIX = "/uploads/events/"

MAX_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_PIXELS = 40_000_000       # ~ 8000 x 5000
MAX_SIDE = 1600               # kaydedilen resmin en uzun kenarı
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}

# Pillow'un genel sınırı: bunun 2 katından büyük resimler hata, arası uyarı verir (uyarıyı da hata sayıyoruz)
Image.MAX_IMAGE_PIXELS = MAX_PIXELS


def ensure_dirs() -> None:
    for folder in FOLDERS:
        (UPLOAD_DIR / folder).mkdir(parents=True, exist_ok=True)


def save_event_image(file: BinaryIO) -> str:
    return save_image(file, "events")


def save_place_image(file: BinaryIO) -> str:
    return save_image(file, "places")


def save_image(file: BinaryIO, folder: str) -> str:
    """Resmi doğrular, küçültür, JPEG olarak kaydeder ve herkese açık yolunu döndürür."""
    assert folder in FOLDERS
    data = file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Fotoğraf en fazla 5 MB olabilir.")

    not_an_image = HTTPException(
        status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Geçerli bir JPEG, PNG ya da WebP fotoğrafı yükle."
    )
    try:
        with warnings.catch_warnings():
            # Pillow büyük resimlerde sadece uyarı verir; biz uyarıyı da hata sayıyoruz
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(data)) as probe:
                if probe.format not in ALLOWED_FORMATS:
                    raise not_an_image
                probe.verify()  # dosya yapısı bozuk mu?

            # verify() sonrası resim tekrar açılmalı
            with Image.open(BytesIO(data)) as img:
                img = ImageOps.exif_transpose(img)  # telefonda yan çekilen fotoğrafı düzelt
                img = img.convert("RGB")
                img.thumbnail((MAX_SIDE, MAX_SIDE))
                ensure_dirs()
                name = f"{uuid.uuid4().hex}.jpg"
                # exif parametresi verilmediği için EXIF (konum, cihaz bilgisi) kaydedilmez
                img.save(UPLOAD_DIR / folder / name, "JPEG", quality=85, optimize=True)
    except HTTPException:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning, OSError, SyntaxError, ValueError):
        raise not_an_image

    return f"/uploads/{folder}/{name}"


def delete_uploaded_image(url: str | None) -> None:
    """Sadece bizim yüklediğimiz dosyaları siler; dış bağlantılara (Wikimedia) dokunmaz."""
    if not url:
        return
    for folder in FOLDERS:
        prefix = f"/uploads/{folder}/"
        if url.startswith(prefix):
            name = url.removeprefix(prefix)
            if "/" in name or "\\" in name or name.startswith("."):
                return  # beklenmeyen biçim: asla klasör dışına çıkma
            (UPLOAD_DIR / folder / name).unlink(missing_ok=True)
            return
