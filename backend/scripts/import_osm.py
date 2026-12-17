"""OpenStreetMap'ten (Overpass API) Muğla merkezindeki yerleri içe aktarır.

Çalıştırma (backend klasöründe, sanal ortam aktifken):
    python -m scripts.import_osm                      # varsayılan: Muğla merkezi, 6 km
    python -m scripts.import_osm --radius 3000        # daha dar alan
    python -m scripts.import_osm --save osm.json      # ham yanıtı dosyaya da kaydet
    python -m scripts.import_osm --from-file osm.json # internete çıkmadan, kayıtlı dosyadan

Fotoğraflar için ardından: python -m scripts.fetch_photos

Tekrar çalıştırmak güvenlidir: her yer (osm_type, osm_id) ile tanınır, aynı yer ikinci kez
eklenmez, sadece bilgileri güncellenir. Küratörlü (elle eklenmiş) kayıtlara dokunulmaz.
"""

import argparse
import json
import time
from collections import Counter
from pathlib import Path

import httpx
from pydantic import ValidationError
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

# Muğla merkezi (Menteşe)
MUGLA_LAT = 37.2153
MUGLA_LON = 28.3636

# Overpass ücretsiz ve gönüllülerce işletilen bir servis; yoğunken biri cevap vermezse diğerini deneriz
OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
HEADERS = {"User-Agent": "NeYapsam/0.1 (egitim projesi)"}

# Tarihi yer sayılacak "historic" değerleri ve bunlardan açık havada olanlar.
# (memorial, milestone gibi küçük/ilgisiz kayıtları almıyoruz)
HISTORIC_KINDS = {
    "archaeological_site", "ruins", "castle", "fort", "monument", "city_gate",
    "aqueduct", "bridge", "building", "mosque", "church", "manor", "tower",
}
HISTORIC_OUTDOOR = {
    "archaeological_site", "ruins", "castle", "fort", "monument", "city_gate",
    "aqueduct", "bridge",
}


def build_query(lat: float, lon: float, radius_m: int) -> str:
    """Overpass QL sorgusu. nwr = node + way + relation; 'out center' alanlar için orta nokta verir."""
    around = f"around:{radius_m},{lat},{lon}"
    return f"""
[out:json][timeout:90];
(
  nwr({around})["amenity"="cafe"]["name"];
  nwr({around})["leisure"="park"]["name"];
  nwr({around})["tourism"="viewpoint"];
  nwr({around})["tourism"="museum"]["name"];
  nwr({around})["historic"]["name"];
);
out center tags;
"""


def fetch(query: str, retries: int = 3) -> dict:
    """Sunucuları sırayla dener; hepsi meşgulse bekleyip tekrar dener (2, 4, 8 sn...)."""
    last_error = None
    for attempt in range(retries):
        for url in OVERPASS_URLS:
            try:
                response = httpx.post(url, data={"data": query}, headers=HEADERS, timeout=120)
                is_json = "json" in response.headers.get("content-type", "")
                if response.status_code == 200 and is_json:
                    return response.json()
                # Meşgul sunucular bazen 200 koduyla JSON yerine bir HTML hata sayfası döndürür
                reason = "JSON yerine hata sayfası döndü" if response.status_code == 200 else f"HTTP {response.status_code}"
                last_error = f"{url} -> {reason}"
            except httpx.HTTPError as err:
                last_error = f"{url} -> {err}"
            print(f"  Olmadı: {last_error}")
        wait = 2 ** (attempt + 1)
        print(f"  Tüm sunucular meşgul, {wait} sn bekleniyor...")
        time.sleep(wait)
    raise SystemExit(f"Overpass'a ulaşılamadı. Son hata: {last_error}. Biraz sonra tekrar dene.")


def classify(tags: dict) -> dict | None:
    """OSM etiketlerinden bizim kategori ve özelliklerimizi çıkarır. Uygun değilse None."""
    if tags.get("tourism") == "museum":
        return {"category": PlaceCategory.museum, "is_outdoor": False,
                "price_level": PriceLevel.cheap, "energy_level": EnergyLevel.low}
    if tags.get("tourism") == "viewpoint":
        return {"category": PlaceCategory.viewpoint, "is_outdoor": True,
                "price_level": PriceLevel.free, "energy_level": EnergyLevel.medium}
    historic = tags.get("historic")
    if historic in HISTORIC_KINDS:
        return {"category": PlaceCategory.history, "is_outdoor": historic in HISTORIC_OUTDOOR,
                "price_level": PriceLevel.free, "energy_level": EnergyLevel.low}
    if tags.get("leisure") == "park":
        return {"category": PlaceCategory.park, "is_outdoor": True,
                "price_level": PriceLevel.free, "energy_level": EnergyLevel.low}
    if tags.get("amenity") == "cafe":
        return {"category": PlaceCategory.cafe, "is_outdoor": False,
                "price_level": PriceLevel.cheap, "energy_level": EnergyLevel.low}
    return None


def element_to_place(element: dict) -> PlaceCreate | None:
    tags = element.get("tags", {})
    traits = classify(tags)
    if traits is None:
        return None

    # node'ların koordinatı doğrudan, way/relation'larınki "center" içinde gelir
    lat = element.get("lat", element.get("center", {}).get("lat"))
    lon = element.get("lon", element.get("center", {}).get("lon"))
    if lat is None or lon is None:
        return None

    name = tags.get("name:tr") or tags.get("name")
    if not name:
        if traits["category"] != PlaceCategory.viewpoint:
            return None
        name = "Seyir noktası"  # isimsiz seyir noktaları da değerli

    try:
        return PlaceCreate(
            name=name[:200],
            description=(tags.get("description") or None) and tags["description"][:2000],
            latitude=lat,
            longitude=lon,
            source=PlaceSource.osm,
            osm_type=OsmType(element["type"]),
            osm_id=element["id"],
            **traits,
        )
    except ValidationError as err:
        # Tek bir bozuk kayıt yüzünden tüm içe aktarma durmasın
        print(f"  Atlandı {element['type']}/{element['id']}: {err.errors()[0]['msg']}")
        return None


def import_places(data: dict) -> None:
    create_db_and_tables()
    added = updated = kept_curated = ignored = 0
    per_category: Counter = Counter()

    with Session(engine) as session:
        for element in data.get("elements", []):
            place = element_to_place(element)
            if place is None:
                ignored += 1
                continue

            existing = session.exec(
                select(Place).where(Place.osm_type == place.osm_type, Place.osm_id == place.osm_id)
            ).first()

            if existing is None:
                session.add(Place.model_validate(place))
                added += 1
            elif existing.source == PlaceSource.curated:
                kept_curated += 1  # elle girdiğin bilgiler OSM'ninkinden önceliklidir
                continue
            else:
                # Fotoğraf alanları fetch_photos betiğinden gelir; OSM güncellemesi onları silmesin
                existing.sqlmodel_update(place.model_dump(exclude={"image_url", "image_attribution"}))
                session.add(existing)
                updated += 1
            per_category[place.category.value] += 1
        session.commit()

    print(f"OSM içe aktarma: {added} eklendi, {updated} güncellendi, "
          f"{kept_curated} küratörlü kayda dokunulmadı, {ignored} uygun olmayan kayıt atlandı.")
    for category, count in per_category.most_common():
        print(f"  {category:<10} {count}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Overpass'tan Muğla yerlerini içe aktar")
    parser.add_argument("--lat", type=float, default=MUGLA_LAT)
    parser.add_argument("--lon", type=float, default=MUGLA_LON)
    parser.add_argument("--radius", type=int, default=6000, help="metre cinsinden yarıçap")
    parser.add_argument("--save", type=Path, help="ham Overpass yanıtını bu dosyaya kaydet")
    parser.add_argument("--from-file", type=Path, help="Overpass yerine bu JSON dosyasını kullan")
    args = parser.parse_args()

    if args.from_file:
        data = json.loads(args.from_file.read_text(encoding="utf-8"))
    else:
        print(f"Overpass sorgulanıyor ({args.lat}, {args.lon}, {args.radius} m)...")
        data = fetch(build_query(args.lat, args.lon, args.radius))
        if args.save:
            args.save.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            print(f"Ham yanıt kaydedildi: {args.save}")

    import_places(data)


if __name__ == "__main__":
    main()
