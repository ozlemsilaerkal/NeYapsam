"""Elle seçilmiş (küratörlü) Muğla yerlerini veritabanına ekler.

Çalıştırma (backend klasöründe, sanal ortam aktifken):
    python -m scripts.seed_curated

Betik tekrar tekrar çalıştırılabilir: kayıt zaten varsa yenisini eklemez, bilgilerini günceller.

Koordinat kuralı: koordinatlar UYDURULMAZ. Her yerin koordinatı OpenStreetMap'ten alındı
(osm_type/osm_id ile doğrulanabilir: https://www.openstreetmap.org/<tür>/<numara>).
OSM'de bulunamayan yerlerin latitude/longitude değeri None bırakıldı; betik bunları atlar.
Google Maps'te yere sağ tıklayıp çıkan "enlem, boylam" değerini yazarak doldurabilirsin.
"""

from sqlmodel import Session, select

from app.database import create_db_and_tables, engine
from app.models import (
    EnergyLevel,
    OsmType,
    Place,
    PlaceCategory,
    PlaceCreate,
    PlaceSource,
    PriceLevel,
)

CURATED_PLACES = [
    {
        "name": "Mobolla Antik Kenti",
        "description": "Muğla'daki antik kent kalıntıları.",
        "category": PlaceCategory.history,
        # OSM'de kayıtlı değil (2026-12-17'de arandı). Koordinatı doğrulayıp buraya yaz.
        "latitude": None,
        "longitude": None,
        "is_outdoor": True,
        "price_level": PriceLevel.free,
        "energy_level": EnergyLevel.medium,
    },
    {
        "name": "Muğla Müzesi",
        "description": "Muğla merkezde, Konakaltı yakınında müze.",
        "category": PlaceCategory.museum,
        "latitude": 37.217422,
        "longitude": 28.368564,
        "osm_type": OsmType.relation,
        "osm_id": 9685368,
        "is_outdoor": False,
        "price_level": PriceLevel.cheap,  # tahmini, giriş ücretini kontrol et
        "energy_level": EnergyLevel.low,
    },
    {
        "name": "Kurşunlu Camii",
        "description": "Muğla merkezde tarihi cami.",
        "category": PlaceCategory.history,
        "latitude": 37.216755,
        "longitude": 28.364614,
        "osm_type": OsmType.way,
        "osm_id": 696499764,
        "is_outdoor": False,
        "price_level": PriceLevel.free,
        "energy_level": EnergyLevel.low,
    },
    {
        "name": "Yılanlı Dağı",
        "description": "Menteşe sınırlarında doğa yürüyüşü için bir zirve.",
        "category": PlaceCategory.nature,
        "latitude": 37.231833,
        "longitude": 28.654591,
        "osm_type": OsmType.node,
        "osm_id": 2719632706,
        "is_outdoor": True,
        "price_level": PriceLevel.free,
        "energy_level": EnergyLevel.high,
    },
]


def find_existing(session: Session, data: PlaceCreate) -> Place | None:
    """Önce OSM kimliğiyle, yoksa isimle (sadece küratörlü kayıtlar arasında) arar."""
    if data.osm_id is not None:
        statement = select(Place).where(
            Place.osm_type == data.osm_type, Place.osm_id == data.osm_id
        )
    else:
        statement = select(Place).where(
            Place.name == data.name, Place.source == PlaceSource.curated
        )
    return session.exec(statement).first()


def seed() -> None:
    create_db_and_tables()
    added = updated = 0
    skipped: list[str] = []

    with Session(engine) as session:
        for raw in CURATED_PLACES:
            if raw.get("latitude") is None or raw.get("longitude") is None:
                skipped.append(raw["name"])
                continue

            # PlaceCreate'ten geçirmek, API'deki doğrulamanın aynısını burada da uygular
            data = PlaceCreate(**raw, source=PlaceSource.curated)
            existing = find_existing(session, data)
            if existing is None:
                session.add(Place.model_validate(data))
                added += 1
            else:
                # Sadece burada yazılı alanlar güncellenir (ör. fetch_photos'un eklediği fotoğraf kalır)
                existing.sqlmodel_update(data.model_dump(exclude_unset=True))
                session.add(existing)
                updated += 1
        session.commit()

    print(f"Küratörlü yerler: {added} eklendi, {updated} güncellendi.")
    for name in skipped:
        print(f"  UYARI: '{name}' atlandı, koordinatı eksik (scripts/seed_curated.py içinde doldur).")


if __name__ == "__main__":
    seed()
